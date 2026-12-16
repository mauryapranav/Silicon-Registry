from .support_groups import SupportGroupViewSet
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views, api
from .evidence import download_attachment
from .session import session_info
from . import contribution_api as workflow
from . import catalog_proposals as catalog
from .revision_assets import DraftAssetsView, DraftAssetDeleteView, revision_asset

app_name = 'registry'

router = DefaultRouter()
router.register(r'users', api.UserViewSet)
router.register(r'machines', api.MachineViewSet)
router.register(r'distros', api.DistroViewSet)
router.register(r'components', api.ComponentViewSet)
router.register(r'reports', api.ReportViewSet)
router.register(r'comments', api.CommentViewSet)
router.register(r'driver-fixes', api.DriverFixViewSet)
router.register(r'help-groups', SupportGroupViewSet, basename='helpgroup')

urlpatterns = [
    path('api/v1/catalog/<str:kind>/<int:pk>/sources/', api.catalog_sources),
    path('api/v1/contributors/', api.contributor_scores),
    path('api/v1/contributors/<int:pk>/', api.user_profile),
    path('api/v1/reports/<int:pk>/discussion/', api.report_discussion),
    path('api/v1/reports/<int:pk>/flag/', api.report_flag),
    path('api/v1/catalog/proposals/', catalog.CatalogProposalsView.as_view()),
    path('api/v1/moderation/catalog/', catalog.CatalogProposalQueueView.as_view()),
    path('api/v1/moderation/catalog/<int:pk>/', catalog.CatalogProposalDecisionView.as_view()),
    path('api/v1/drafts/<int:pk>/assets/', DraftAssetsView.as_view()),
    path('api/v1/drafts/<int:pk>/assets/<int:asset_id>/', DraftAssetDeleteView.as_view()),
    path('api/v1/evidence/<int:pk>/', revision_asset),
    path('api/v1/catalog/legacy/<str:kind>/<slug:slug>/', api.legacy_hardware),
    path('api/v1/feature-summary/', api.feature_summary),
    path('api/v1/hardware-reports/', api.hardware_reports),
    path('api/v1/drafts/', workflow.DraftListView.as_view()),
    path('api/v1/drafts/<int:pk>/', workflow.DraftDetailView.as_view()),
    path('api/v1/drafts/<int:pk>/preview/', workflow.DraftPreviewView.as_view()),
    path('api/v1/drafts/<int:pk>/submit/', workflow.DraftSubmitView.as_view()),
    path('api/v1/me/contributions/', workflow.ContributionsView.as_view()),
    path('api/v1/moderation/queue/', workflow.ModerationQueueView.as_view()),
    path('api/v1/revisions/<int:pk>/decision/', workflow.RevisionDecisionView.as_view()),
    path('api/v1/reports/<int:pk>/retract/', workflow.ReportRetractView.as_view()),
    path('api/v1/session/', session_info, name='session_info'),
    path('attachments/<int:pk>/download/', download_attachment, name='attachment_download'),
    # API v1
    path('api/v1/', include(router.urls)),

    # Core pages
    path('',                               views.homepage,        name='homepage'),
    path('about/',                         views.about,           name='about'),
    path('search/',                        views.search,          name='search'),
    path('leaderboard/',                   views.leaderboard,     name='leaderboard'),

    # Machines (slug-based)
    path('machines/',                      views.machine_list,    name='machine_list'),
    path('machines/add/',                  views.machine_add,     name='machine_add'),
    path('machines/<slug:slug>/',          views.machine_detail,  name='machine_detail'),
    path('machines/pk/<int:pk>/',          views.machine_detail_by_pk, name='machine_detail_pk'),

    # Components (slug-based)
    path('components/<slug:slug>/',        views.component_detail, name='component_detail'),
    path('components/pk/<int:pk>/',        views.component_detail_by_pk, name='component_detail_pk'),

    # Distros (slug-based)
    path('distros/<slug:slug>/',           views.distro_detail,    name='distro_detail'),
    path('distros/pk/<int:pk>/',           views.distro_detail_by_pk, name='distro_detail_pk'),

    # Reports
    path('reports/submit/',                views.report_submit,   name='report_submit'),
    path('reports/<int:pk>/',              views.report_detail,   name='report_detail'),

    # Driver fixes
    path('fixes/submit/',                  views.fix_submit,      name='fix_submit'),

    # Voting
    path('vote/<str:model>/<int:pk>/<str:vote_type>/', views.cast_vote, name='cast_vote'),

    # Users
    path('profile/edit/',                  views.profile_edit,    name='profile_edit'),
    path('profile/<str:username>/',        views.user_profile,    name='user_profile'),

    # Actions (HTMX endpoints)
    path('reports/<int:pk>/flag/',         views.flag_report,     name='flag_report'),
    path('reports/<int:pk>/comment/',      views.add_comment,     name='add_comment'),
    path('machines/pk/<int:pk>/suggest-spec/', views.suggest_spec, name='suggest_spec'),

    # Moderator dashboard
    path('mod/',                           views.mod_dashboard,   name='mod_dashboard'),
    path('mod/reports/',                   views.mod_reports,     name='mod_reports'),
    path('mod/reports/<int:pk>/approve/',  views.mod_approve_report, name='mod_approve_report'),
    path('mod/reports/<int:pk>/reject/',   views.mod_reject_report,  name='mod_reject_report'),
    path('mod/specs/',                     views.mod_specs,       name='mod_specs'),
    path('mod/fixes/',                     views.mod_fixes,       name='mod_fixes'),
    path('mod/trust/',                     views.mod_trust,       name='mod_trust'),
    path('mod/groups/',                    views.mod_groups,      name='mod_groups'),
    path('mod/users/',                     views.mod_users,       name='mod_users'),

    # HTMX partials
    path('partials/machine-cards/',        views.partial_machine_cards,  name='partial_machine_cards'),
    path('partials/navbar-search/',        views.partial_navbar_search,  name='partial_navbar_search'),
    path('partials/load-more-reports/',    views.partial_load_more,      name='partial_load_more'),

    # API
    path('api/machines/',                  views.api_machines,    name='api_machines'),
    path('api/reports/',                   views.api_reports,     name='api_reports'),
    path('api/components/',                views.api_components,  name='api_components'),
    path('api/distros/',                   views.api_distros,     name='api_distros'),

    # Error pages
    path('404/',                           views.error_404,       name='error_404'),
    path('500/',                           views.error_500,       name='error_500'),
]
