"""Additive evidence records; legacy report IDs remain permanent."""
import uuid
from django.db import models
from django.core.exceptions import ValidationError

class ImmutableRecord(models.Model):
    class Meta:
        abstract = True
    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError('Submitted records are immutable.')
        return super().save(*args, **kwargs)

class Publication(models.Model):
    report = models.OneToOneField('Report', on_delete=models.CASCADE, related_name='publication')
    current = models.ForeignKey('Revision', null=True, on_delete=models.PROTECT, related_name='+')
    contributor_key = models.UUIDField(default=uuid.uuid4, editable=False)
    legacy_approved = models.BooleanField(default=False)
    retracted = models.BooleanField(default=False)

class Draft(models.Model):
    report = models.OneToOneField('Report', on_delete=models.CASCADE, related_name='draft')
    owner = models.ForeignKey('User', on_delete=models.CASCADE)
    base_revision = models.ForeignKey('Revision', null=True, on_delete=models.PROTECT, related_name='+')
    document = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

class HardwareVariant(models.Model):
    machine = models.ForeignKey('Machine', on_delete=models.PROTECT, related_name='variants')
    name = models.CharField(max_length=160)
    sku = models.CharField(max_length=100)

    class Meta:
        ordering = ['name', 'pk']
        constraints = [models.UniqueConstraint(fields=['machine', 'sku'], name='unique_machine_variant_sku')]

    def __str__(self):
        return f'{self.machine} / {self.name} ({self.sku})'


class Revision(ImmutableRecord):
    report = models.ForeignKey('Report', on_delete=models.CASCADE, related_name='revisions')
    parent = models.ForeignKey('self', null=True, on_delete=models.PROTECT)
    tested_variant = models.ForeignKey(HardwareVariant, null=True, on_delete=models.PROTECT, related_name='+')
    tested_machine = models.ForeignKey('Machine', null=True, on_delete=models.PROTECT, related_name='+')
    tested_component = models.ForeignKey('Component', null=True, on_delete=models.PROTECT, related_name='+')
    document = models.JSONField()
    schema_version = models.PositiveIntegerField(default=1)
    submitted_at = models.DateTimeField(auto_now_add=True)

class RevisionState(models.Model):
    revision = models.OneToOneField(Revision, on_delete=models.CASCADE, related_name='workflow')
    report = models.OneToOneField('Report', on_delete=models.CASCADE, related_name='pending_revision')

class Observation(ImmutableRecord):
    revision = models.ForeignKey(Revision, on_delete=models.CASCADE, related_name='observations')
    feature = models.CharField(max_length=80)
    outcome = models.CharField(max_length=20)
    component = models.ForeignKey('Component', null=True, on_delete=models.PROTECT)
    slot = models.CharField(max_length=80, blank=True)
    document = models.JSONField()

class ReviewDecision(ImmutableRecord):
    revision = models.OneToOneField(Revision, on_delete=models.PROTECT, related_name='review_decision')
    actor = models.ForeignKey('User', null=True, on_delete=models.SET_NULL)
    verdict = models.CharField(max_length=10)
    reason = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

class ContributionOperation(models.Model):
    actor = models.ForeignKey('User', on_delete=models.CASCADE)
    operation = models.CharField(max_length=30)
    key = models.CharField(max_length=128)
    payload_hash = models.CharField(max_length=64)
    result = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['actor','operation','key'], name='unique_contribution_operation')]

class Retraction(ImmutableRecord):
    report = models.ForeignKey('Report', on_delete=models.CASCADE)
    actor = models.ForeignKey('User', null=True, on_delete=models.SET_NULL)
    reason = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

class RevisionAsset(models.Model):
    """Bounded evidence stored transactionally with its draft or revision."""

    draft = models.ForeignKey(Draft, null=True, on_delete=models.CASCADE, related_name='assets')
    revision = models.ForeignKey(Revision, null=True, on_delete=models.CASCADE, related_name='assets')
    filename = models.CharField(max_length=200)
    media_type = models.CharField(max_length=40)
    content = models.BinaryField(editable=False)
    size = models.PositiveIntegerField()

    class Meta:
        constraints = [models.CheckConstraint(
            condition=(models.Q(draft__isnull=False, revision__isnull=True) |
                       models.Q(draft__isnull=True, revision__isnull=False)),
            name='asset_has_one_evidence_parent',
        )]

class CatalogProposal(models.Model):
    owner = models.ForeignKey('User', on_delete=models.CASCADE, related_name='catalog_proposals')
    kind = models.CharField(max_length=12)
    label = models.CharField(max_length=200)
    source_notes = models.CharField(max_length=2000, blank=True)
    status = models.CharField(max_length=10, default='pending')
    machine = models.ForeignKey('Machine', null=True, on_delete=models.PROTECT, related_name='+')
    component = models.ForeignKey('Component', null=True, on_delete=models.PROTECT, related_name='+')
    reviewer = models.ForeignKey('User', null=True, on_delete=models.SET_NULL, related_name='+')
    reason = models.CharField(max_length=2000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class CatalogSource(models.Model):
    """Primary source retained for a reviewed catalog identity."""

    variant = models.ForeignKey(HardwareVariant, null=True, on_delete=models.CASCADE, related_name='catalog_sources')
    component = models.ForeignKey('Component', null=True, on_delete=models.CASCADE, related_name='catalog_sources')
    distro = models.ForeignKey('Distro', null=True, on_delete=models.CASCADE, related_name='catalog_sources')
    url = models.URLField(max_length=2048)
    title = models.CharField(max_length=200)
    accessed_on = models.DateField()

    class Meta:
        ordering = ['pk']
        constraints = [
            models.CheckConstraint(condition=(
                models.Q(variant__isnull=False, component__isnull=True, distro__isnull=True) |
                models.Q(variant__isnull=True, component__isnull=False, distro__isnull=True) |
                models.Q(variant__isnull=True, component__isnull=True, distro__isnull=False)
            ), name='catalog_source_one_identity'),
            models.UniqueConstraint(fields=['variant', 'url'], name='catalog_source_variant_url_unique'),
            models.UniqueConstraint(fields=['component', 'url'], name='catalog_source_component_url_unique'),
            models.UniqueConstraint(fields=['distro', 'url'], name='catalog_source_distro_url_unique'),
        ]
