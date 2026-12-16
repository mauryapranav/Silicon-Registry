"""Explicit transactional contribution commands. Transport never writes workflow state."""
import copy
import hashlib
import json
import re
from datetime import date
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from .models import (Report, User, Machine, HardwareVariant, Component, TrustEvent, Publication, Draft, Revision,
    RevisionState, Observation, ReviewDecision, ContributionOperation, Retraction, RevisionAsset)
from .moderation import require_reviewer

class Conflict(Exception):
    pass

def authenticated(actor):
    if not actor.is_authenticated or not actor.is_active:
        raise PermissionDenied('Sign in required.')

def owned(actor, report):
    authenticated(actor)
    if report.user_id != actor.pk:
        raise PermissionDenied('This contribution belongs to another member.')

def asset_list(queryset):
    return [{**row, 'url': f"/api/v1/evidence/{row['id']}/"}
            for row in queryset.order_by('pk').values('id', 'filename', 'size')]


def draft_data(draft):
    return {'id':draft.pk,'report_id':draft.report_id,'version':draft.version,'document':draft.document, 'assets': asset_list(draft.assets)}

def revision_data(revision):
    decision = ReviewDecision.objects.filter(revision=revision).first()
    return {'id':revision.pk,'report_id':revision.report_id,'document':revision.document,
        'assets':asset_list(revision.assets), 'submitted_at':revision.submitted_at.isoformat(),'status':decision.verdict if decision else ('pending' if RevisionState.objects.filter(revision=revision).exists() else 'withdrawn')}

def validate(document, complete=False):
    if not isinstance(document,dict) or len(json.dumps(document)) > 100000:
        raise ValidationError('Document must be an object smaller than 100 KB.')
    allowed={'title','subject','environment','observations','notes'}
    if set(document)-allowed:
        raise ValidationError('Unknown document fields.')
    for field,limit in [('title',200),('notes',20000)]:
        if field in document and (not isinstance(document[field],str) or len(document[field])>limit):
            raise ValidationError(f'Invalid {field}.')
    subject=document.get('subject',{})
    env=document.get('environment',{})
    obs=document.get('observations',[])
    if not isinstance(subject,dict) or not isinstance(env,dict) or not isinstance(obs,list) or len(obs)>100:
        raise ValidationError('Invalid subject, environment or observations.')
    if set(subject)-{'kind','machine_id','component_id','variant_id','label','configuration'} or set(env)-{'distro_release','kernel','test_date','drivers','firmware','session'}:
        raise ValidationError('Unknown subject or environment fields.')
    for value in env.values():
        if not isinstance(value,str) or len(value)>300:
            raise ValidationError('Environment values must be text of at most 300 characters.')
    label = subject.get('label', '')
    if not isinstance(label, str) or len(label) > 200:
        raise ValidationError('Hardware label must be text of at most 200 characters.')
    if subject.get('kind') not in (None,'oem','custom','component'):
        raise ValidationError('Unknown subject kind.')
    for field,model in [('machine_id',Machine),('component_id',Component)]:
        value=subject.get(field)
        if value is not None and (type(value) is not int or not model.objects.filter(pk=value).exists()):
            raise ValidationError(f'Unknown {field}.')
    variant_id = subject.get('variant_id')
    if variant_id is not None:
        if type(variant_id) is not int or not HardwareVariant.objects.filter(pk=variant_id, machine_id=subject.get('machine_id')).exists():
            raise ValidationError('Choose a hardware variant from the selected computer.')
    configuration=subject.get('configuration',[])
    if not isinstance(configuration,list) or len(configuration)>50:
        raise ValidationError('Configuration must have at most 50 instances.')
    slots=set()
    for item in configuration:
        if not isinstance(item,dict) or set(item)-{'slot','component_id','label'} or not isinstance(item.get('slot'),str) or not 1<=len(item['slot'])<=80 or item['slot'] in slots:
            raise ValidationError('Configuration requires unique named slots.')
        slots.add(item['slot'])
        if type(item.get('component_id')) is not int or not Component.objects.filter(pk=item['component_id']).exists():
            raise ValidationError('Configuration requires canonical components.')
    seen=set()
    for item in obs:
        if not isinstance(item,dict) or set(item)-{'feature','outcome','slot','component_id','notes','workaround','evidence'}:
            raise ValidationError('Invalid observation fields.')
        if not isinstance(item.get('feature'),str) or not 1<=len(item['feature'])<=80 or item.get('outcome') not in ('works','workaround','issues','fails','not_tested','not_present'):
            raise ValidationError('Each observation requires a feature and explicit outcome.')
        for key in ('slot','notes','workaround','evidence'):
            if key in item and (not isinstance(item[key],str) or len(item[key])>10000):
                raise ValidationError('Observation text is invalid.')
        if len(item.get('slot',''))>80:
            raise ValidationError('Slot is too long.')
        cid=item.get('component_id')
        if cid is not None and (type(cid) is not int or not Component.objects.filter(pk=cid).exists()):
            raise ValidationError('Unknown observation component.')
        if item.get('slot') and not any(x['slot']==item['slot'] and x['component_id']==cid for x in configuration):
            raise ValidationError('Observation slot must match configuration component.')
        identity=(item['feature'],item.get('slot',''),cid)
        if identity in seen:
            raise ValidationError('Duplicate observation.')
        seen.add(identity)
        if complete and item['outcome']=='workaround' and not item.get('workaround','').strip():
            raise ValidationError('Describe the workaround.')
    if complete:
        if not document.get('title','').strip() or not obs:
            raise ValidationError('A title and at least one observation are required.')
        kind=subject.get('kind')
        if kind not in ('oem','custom','component') or (kind=='oem' and not subject.get('machine_id')) or (kind=='component' and not subject.get('component_id')) or (kind=='custom' and not subject.get('label')):
            raise ValidationError('Choose a complete hardware subject.')
        if (kind != 'oem' and subject.get('machine_id')) or (kind != 'component' and subject.get('component_id')):
            raise ValidationError('Hardware identifiers do not match the selected subject type.')
        if not all(env.get(k,'').strip() for k in ('distro_release','kernel','test_date')):
            raise ValidationError('Distribution release, tested kernel and test date are required.')
        if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', env['test_date']):
            raise ValidationError('Test date must use YYYY-MM-DD.')
        try:
            tested=date.fromisoformat(env['test_date'])
        except ValueError:
            raise ValidationError('Test date must use YYYY-MM-DD.')
        if tested>timezone.localdate():
            raise ValidationError('Test date cannot be in the future.')
    return document

def version_check(draft, version):
    if type(version) is not int or draft.version!=version:
        raise Conflict('Draft changed. Reload before saving or submitting.')

def operation(actor, name, key, payload, action):
    authenticated(actor)
    if not isinstance(key,str) or not 1<=len(key)<=128:
        raise ValidationError('An operation key of 1 to 128 characters is required.')
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    entry, created = ContributionOperation.objects.get_or_create(
        actor=actor, operation=name, key=key, defaults={'payload_hash': digest, 'result': {}},
    )
    if not created:
        if entry.payload_hash != digest:
            raise Conflict('Operation key already used with a different payload.')
        return entry.result
    entry.result = action()
    entry.save(update_fields=['result'])
    return entry.result

@transaction.atomic
def open_draft(*,actor,report_id=None):
    authenticated(actor)
    if report_id:
        report=Report.objects.select_for_update().get(pk=report_id, user=actor)
        owned(actor,report)
    else:
        report=Report.objects.create(user=actor,title='',description='',report_type='MACHINE_ONLY')
    User.objects.select_for_update().get(pk=actor.pk)
    prior_key = Publication.objects.filter(report__user_id=actor.pk).values_list('contributor_key', flat=True).first()
    defaults = {'legacy_approved': report.status == 'APPROVED'}
    if prior_key:
        defaults['contributor_key'] = prior_key
    Publication.objects.get_or_create(report=report, defaults=defaults)
    if RevisionState.objects.filter(report=report).exists():
        raise Conflict('A revision is already awaiting review.')
    existing=Draft.objects.filter(report=report).first()
    if existing:
        return draft_data(existing)
    base=report.revisions.order_by('-pk').first()
    document=copy.deepcopy(base.document) if base else {}
    return draft_data(Draft.objects.create(report=report,owner=actor,base_revision=base,document=document))

@transaction.atomic
def save_draft(*,actor,draft_id,version,document):
    draft=Draft.objects.select_for_update().select_related('report').get(pk=draft_id)
    owned(actor,draft.report)
    version_check(draft,version)
    validate(document)
    draft.document=copy.deepcopy(document)
    draft.version+=1
    draft.save()
    return draft_data(draft)

def preview(*,actor,draft_id,version):
    draft=Draft.objects.select_related('report').get(pk=draft_id)
    owned(actor,draft.report)
    version_check(draft,version)
    errors=[]
    try:
        validate(draft.document,True)
    except ValidationError as exc:
        errors=exc.messages
    return {**draft_data(draft),'valid':not errors,'errors':errors}

@transaction.atomic
def submit(*,actor,draft_id,version,operation_key):
    def action():
        draft=Draft.objects.select_for_update().select_related('report').get(pk=draft_id, owner=actor)
        report=Report.objects.select_for_update().get(pk=draft.report_id)
        owned(actor,report)
        version_check(draft,version)
        validate(draft.document,True)
        if RevisionState.objects.filter(report=report).exists():
            raise Conflict('A revision is already awaiting review.')
        document=copy.deepcopy(draft.document)
        subject=document['subject']
        # Catalog labels are frozen by the server, not trusted from the client.
        if subject.get('machine_id'):
            subject['label'] = str(Machine.objects.get(pk=subject['machine_id']))
            if subject.get('variant_id'):
                variant = HardwareVariant.objects.get(pk=subject['variant_id'])
                subject['label'] += f' / {variant.name} ({variant.sku})'
        if subject.get('component_id'):
            subject['label']=str(Component.objects.get(pk=subject['component_id']))
        for item in subject.get('configuration',[]):
            item['label']=str(Component.objects.get(pk=item['component_id']))
        revision = Revision.objects.create(report=report, parent=draft.base_revision, document=document,
            tested_machine_id=subject.get('machine_id'), tested_component_id=subject.get('component_id'),
            tested_variant_id=subject.get('variant_id'))
        RevisionState.objects.create(report=report,revision=revision)
        Observation.objects.bulk_create([Observation(revision=revision,feature=x['feature'],outcome=x['outcome'],component_id=x.get('component_id'),slot=x.get('slot',''),document=x) for x in document['observations']])
        RevisionAsset.objects.filter(draft=draft).update(draft=None, revision=revision)
        draft.delete()
        return revision_data(revision)
    return operation(actor,'submit',operation_key,{'draft_id':draft_id,'version':version},action)

@transaction.atomic
def decide(*,actor,revision_id,verdict,reason,operation_key):
    require_reviewer(actor)
    def action():
        if verdict not in ('approve','reject') or not isinstance(reason,str) or not 1<=len(reason.strip())<=2000:
            raise ValidationError('A verdict and decision reason are required.')
        revision=Revision.objects.get(pk=revision_id)
        report=Report.objects.select_for_update().get(pk=revision.report_id)
        if report.user_id==actor.pk:
            raise PermissionDenied('You cannot review your own report.')
        if not RevisionState.objects.filter(report=report,revision=revision).exists():
            raise Conflict('This revision is no longer pending.')
        publication=Publication.objects.select_for_update().get(report=report)
        ReviewDecision.objects.create(revision=revision,actor=actor,verdict=verdict,reason=reason.strip())
        if verdict=='approve':
            publication.current=revision
            publication.retracted=False
            publication.save()
            Report.objects.filter(pk=report.pk).update(status='APPROVED',title=revision.document['title'],updated_at=timezone.now(),machine_id=revision.document['subject'].get('machine_id'),component_id=revision.document['subject'].get('component_id'))
            if report.user_id and not publication.legacy_approved:
                _,created=TrustEvent.objects.get_or_create(cause_key=f'report:{report.pk}:first-approval',defaults={'user_id':report.user_id,'event_type':'REPORT_APPROVED','points_delta':1,'accounted':True,'approved_by':actor,'notes':'First evidence publication.'})
                if created:
                    User.objects.filter(pk=report.user_id).update(positive_score=F('positive_score')+1)
        elif not publication.current_id and not publication.legacy_approved:
            Report.objects.filter(pk=report.pk).update(status='REJECTED')
        RevisionState.objects.filter(report=report).delete()
        return revision_data(revision)
    return operation(actor,'decide',operation_key,{'revision_id':revision_id,'verdict':verdict,'reason':reason},action)

@transaction.atomic
def retract(*,actor,report_id,reason,operation_key):
    def action():
        reports = Report.objects.select_for_update()
        try:
            require_reviewer(actor)
        except PermissionDenied:
            reports = reports.filter(user=actor)
        report = reports.get(pk=report_id)
        if not isinstance(reason,str) or not 1<=len(reason.strip())<=2000:
            raise ValidationError('A retraction reason is required.')
        publication,_=Publication.objects.get_or_create(report=report,defaults={'legacy_approved':report.status=='APPROVED'})
        publication.current=None
        publication.retracted=True
        publication.save()
        RevisionState.objects.filter(report=report).delete()
        Retraction.objects.create(report=report,actor=actor,reason=reason.strip())
        Report.objects.filter(pk=report.pk).update(status='REJECTED')
        return {'report_id':report.pk,'status':'retracted'}
    return operation(actor,'retract',operation_key,{'report_id':report_id,'reason':reason},action)

def published_document(report):
    publication=Publication.objects.select_related('current').filter(report_id=report.pk,retracted=False).first()
    return copy.deepcopy(publication.current.document) if publication and publication.current_id else None

def published_observations():
    return Observation.objects.filter(revision__report__publication__retracted=False,revision__report__publication__current_id=F('revision_id'))
