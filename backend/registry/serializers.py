from rest_framework import serializers
from django.urls import reverse
from .scores import report_compatibility
from django.contrib.contenttypes.models import ContentType
from .models import (
    User, Machine, HardwareVariant, Distro, Component, Report, CompStatus, 
    Comment, Vote, Flag, Benchmark, DriverFix, TrustEvent, 
    ReportAttachment, HelpGroup, HelpGroupMembership, 
    HelpGroupMessage, UserMachine, MachineSpec, SpecSuggestion
)

class UserSerializer(serializers.ModelSerializer):
    trust_ratio = serializers.ReadOnlyField()
    needs_moderation = serializers.ReadOnlyField()

    class Meta:
        model = User
        fields = [
            'id', 'username', 'role_type', 'bio', 'avatar',
            'positive_score', 'negative_score', 'is_verified', 
            'github_username', 'trust_ratio', 'needs_moderation'
        ]
        read_only_fields = fields

class MachineSpecSerializer(serializers.ModelSerializer):
    class Meta:
        model = MachineSpec
        fields = '__all__'

class HardwareVariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = HardwareVariant
        fields = ('id', 'name', 'sku')


class MachineSerializer(serializers.ModelSerializer):
    variants = HardwareVariantSerializer(many=True, read_only=True)
    spec = MachineSpecSerializer(read_only=True)
    report_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Machine
        fields = ['id', 'vendor', 'series', 'model_name', 'cpu_family', 'form_factor', 'spec', 'report_count', 'variants']

class DistroSerializer(serializers.ModelSerializer):
    report_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Distro
        fields = ['id', 'name', 'version', 'kernel_default', 'report_count']

class ComponentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Component
        fields = ['id', 'type', 'name', 'driver']

class CompStatusSerializer(serializers.ModelSerializer):
    component_details = ComponentSerializer(source='component', read_only=True)

    class Meta:
        model = CompStatus
        fields = ['id', 'report', 'component', 'component_details', 'status', 'notes']

class ReportAttachmentSerializer(serializers.ModelSerializer):
    file = serializers.SerializerMethodField()

    def get_file(self, obj):
        return reverse('registry:attachment_download', kwargs={'pk': obj.pk})

    class Meta:
        model = ReportAttachment
        fields = ['id', 'file', 'file_type', 'original_filename', 'uploaded_at']

class BenchmarkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Benchmark
        fields = '__all__'

class ReportSerializer(serializers.ModelSerializer):
    evidence = serializers.SerializerMethodField()
    evidence_files = serializers.SerializerMethodField()
    compatibility = serializers.SerializerMethodField()

    def get_compatibility(self, obj):
        document = self.get_evidence(obj)
        return report_compatibility(document) if document else None

    def get_evidence_files(self, obj):
        from .contributions import asset_list

        publication = getattr(obj, 'publication', None)
        if not publication or not publication.current_id or publication.retracted:
            return []
        return asset_list(publication.current.assets)


    def get_evidence(self, obj):
        publication = getattr(obj, 'publication', None)
        return publication.current.document if publication and publication.current_id and not publication.retracted else None

    def to_representation(self, instance):
        result = super().to_representation(instance)
        evidence = result['evidence']
        result['compatibility_score'] = None
        if evidence is not None:
            result.update({
                'title': evidence['title'], 'description': evidence.get('notes', ''),
                'kernel_version': evidence['environment']['kernel'],
                'boot_status': None, 'distro': None, 'distro_details': None,
                'comp_statuses': [], 'attachments': [], 'benchmarks': [],
                'compatibility_score': result['compatibility']['score'],
            })
        return result

    user_details = UserSerializer(source='user', read_only=True)
    machine_details = MachineSerializer(source='machine', read_only=True)
    distro_details = DistroSerializer(source='distro', read_only=True)
    component_details = ComponentSerializer(source='component', read_only=True)
    comp_statuses = CompStatusSerializer(many=True, read_only=True)
    attachments = ReportAttachmentSerializer(many=True, read_only=True)
    benchmarks = BenchmarkSerializer(many=True, read_only=True)
    
    upvotes = serializers.IntegerField(read_only=True)
    downvotes = serializers.IntegerField(read_only=True)

    class Meta:
        model = Report
        fields = [
            'id', 'user', 'user_details', 'machine', 'machine_details', 
            'distro', 'distro_details', 'component', 'component_details',
            'report_type', 'title', 'description', 'boot_status', 
            'kernel_version', 'status', 'compatibility_score', 
            'created_at', 'updated_at', 'comp_statuses', 'attachments', 
            'benchmarks', 'upvotes', 'downvotes', 'evidence', 'evidence_files', 'compatibility'
        ]
        read_only_fields = fields

class CommentSerializer(serializers.ModelSerializer):
    user_details = UserSerializer(source='user', read_only=True)

    class Meta:
        model = Comment
        fields = ['id', 'user', 'user_details', 'report', 'content', 'is_verified', 'created_at']
        read_only_fields = fields

class VoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vote
        fields = '__all__'

class DriverFixSerializer(serializers.ModelSerializer):
    class Meta:
        model = DriverFix
        fields = '__all__'

class HelpGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = HelpGroup
        fields = '__all__'
