from django.urls import path, include
from rest_framework.routers import DefaultRouter
from api.core.views.auth import (
    LoginView, RegisterView, ChangePasswordView, UserContextView, LogoutView,
)
from api.core.views.captcha_view import CreateCaptchaView
from api.core.views.home import HomeView
from api.core.views.media import serve_media
from api.core.views.basic import (
    DepartmentViewSet, UserViewSet, CustomerViewSet,
    WarehouseViewSet, ProductCategoryViewSet, ProductViewSet,
)
from api.core.views.business import (
    ContractViewSet, ContractProductViewSet,
    CollectionViewSet, InvoiceViewSet, QuotationViewSet,
)
from api.core.views.service import (
    ServiceViewSet, ServiceDetailViewSet, ReturnProductViewSet,
)
from api.core.views.flow import (
    ProductArchiveViewSet, FlowOutViewSet, FlowReturnViewSet,
)
from api.core.views.production import (
    PlanViewSet, ProductionTaskViewSet,
    ContractFileViewSet, ProductLabelViewSet, ProductDeliveryViewSet,
    ProjectProgressViewSet,
)
from api.core.views.shipping import ProjectNameplateViewSet
from api.core.views import backup as views
from api.core.views.system import (
    CompanyViewSet, UserLogViewSet, AuthRoleViewSet, AccountVaultViewSet,
    ApiCredentialViewSet, MenuColumnViewSet, SystemSettingViewSet, SiteTitleView,
)
from api.core.views.announcement import AnnouncementViewSet
from api.core.views.project_files import (
    ProjectFolderViewSet, ProjectDocumentViewSet,
)
from api.core.views.power_model import (
    PowerTypeViewSet, PowerMultiRuleViewSet, PowerRatingViewSet,
    PowerTopologyViewSet, PowerControlModeViewSet,
    PowerOutputParameterViewSet, PowerRegulationModeViewSet,
    PowerIndustryViewSet, PowerIndustryAttachmentViewSet,
    PowerModelRuleViewSet, PowerModelRuleVersionViewSet,
    PowerModelRecordViewSet, PowerModelAuditLogViewSet,
    PowerModelBootstrapView, PowerModelPreviewView,
)

router = DefaultRouter()
router.register('department', DepartmentViewSet)
router.register('user', UserViewSet)
router.register('customer', CustomerViewSet)
router.register('warehouse', WarehouseViewSet)
router.register('productcategory', ProductCategoryViewSet)
router.register('product', ProductViewSet)
router.register('contract', ContractViewSet)
router.register('contract-product', ContractProductViewSet)
router.register('quotation', QuotationViewSet)
router.register('collection', CollectionViewSet)
router.register('invoice', InvoiceViewSet)
router.register('service', ServiceViewSet)
router.register('servicedetail', ServiceDetailViewSet)
router.register('return-product', ReturnProductViewSet)
router.register('flow-archive', ProductArchiveViewSet)
router.register('flow-out', FlowOutViewSet)
router.register('flow-return', FlowReturnViewSet)
router.register('plan', PlanViewSet)
router.register('project-progress', ProjectProgressViewSet, basename='project-progress')
router.register('task', ProductionTaskViewSet)
router.register('contract-file', ContractFileViewSet)
router.register('product-label', ProductLabelViewSet)
router.register('project-nameplate', ProjectNameplateViewSet, basename='project-nameplate')
router.register('delivery', ProductDeliveryViewSet)
router.register('company', CompanyViewSet)
router.register('system-setting', SystemSettingViewSet, basename='system-setting')
router.register('menu-columns', MenuColumnViewSet, basename='menu-columns')
router.register('log', UserLogViewSet)
router.register('auth-role', AuthRoleViewSet)
router.register('account-vault', AccountVaultViewSet)
router.register('api-credential', ApiCredentialViewSet, basename='api-credential')
router.register('announcement', AnnouncementViewSet)
router.register('project-folder', ProjectFolderViewSet)
router.register('project-document', ProjectDocumentViewSet)
router.register('power-model/config/power-types', PowerTypeViewSet)
router.register('power-model/config/multi-rules', PowerMultiRuleViewSet)
router.register('power-model/config/ratings', PowerRatingViewSet)
router.register('power-model/config/topologies', PowerTopologyViewSet)
router.register('power-model/config/control-modes', PowerControlModeViewSet)
router.register('power-model/config/output-parameters', PowerOutputParameterViewSet)
router.register('power-model/config/regulation-modes', PowerRegulationModeViewSet)
router.register('power-model/config/industries', PowerIndustryViewSet)
router.register('power-model/config/attachments', PowerIndustryAttachmentViewSet)
router.register('power-model/config/rules', PowerModelRuleViewSet)
router.register('power-model/config/versions', PowerModelRuleVersionViewSet)
router.register('power-model/config/audit', PowerModelAuditLogViewSet)
router.register('power-model/records', PowerModelRecordViewSet)

urlpatterns = [
    path('auth/login/', LoginView.as_view(), name='api_login'),
    path('auth/logout/', LogoutView.as_view(), name='api_logout'),
    path('auth/register/', RegisterView.as_view(), name='api_register'),
    path('auth/captcha/', CreateCaptchaView.as_view(), name='api_captcha'),
    path('auth/menus/', UserContextView.as_view(), name='api_user_context'),
    path('auth/change-password/', ChangePasswordView.as_view(), name='api_change_password'),
    path('site-title/', SiteTitleView.as_view(), name='api_site_title'),
    path('home/', HomeView.as_view(), name='api_home'),
    path('power-model/bootstrap/', PowerModelBootstrapView.as_view(), name='power_model_bootstrap'),
    path('power-model/preview/', PowerModelPreviewView.as_view(), name='power_model_preview'),
    path('media/<path:path>', serve_media, name='serve_media'),
    path('backup/list/', views.backup_list, name='backup_list'),
    path('backup/create/', views.backup_create, name='backup_create'),
    path('backup/restore/', views.backup_restore, name='backup_restore'),
    path('backup/restore/latest/', views.backup_restore_latest, name='backup_restore_latest'),
    path('backup/restore/status/', views.backup_restore_status, name='backup_restore_status'),
    path('backup/delete/', views.backup_delete, name='backup_delete'),
    path('database/info/', views.database_info, name='database_info'),
    path('database/test/', views.database_test, name='database_test'),
    path('database/switch/', views.database_switch, name='database_switch'),
    path('', include(router.urls)),
]
