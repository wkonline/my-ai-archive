"""生产计划状态的唯一推导入口。

老系统（8000）与新 API（8001）共用同一个库，状态必须由同一套规则算出，
否则同一个计划在两端显示成不同的状态。所有派单/发货/改量的地方都要调用
这里的函数，不要各自写死 completed_status。
"""
from django.db.models import Sum

from cono import models


def tasked_quantity(plan):
    return models.ProductionTask.objects.filter(
        contract=plan, is_delete=False,
    ).aggregate(total=Sum('quantity'))['total'] or 0


def delivered_quantity(plan):
    return models.ProductDelivery.objects.filter(
        contract=plan, is_delete=False,
    ).aggregate(total=Sum('quantity'))['total'] or 0


def derive_plan_status(plan):
    """返回 (completed_status, completed)。

    - 已发满计划量：已完成
    - 有发货但未发满：部分完成（差额留在列表上，系统不假装完成）
    - 只派了任务单：生产中
    - 都没有：待排产

    判定顺序不能调换。
    """
    Plan = models.Plan
    quantity = plan.quantity or 0
    delivered = delivered_quantity(plan)
    if quantity and delivered >= quantity:
        return Plan.STATUS_COMPLETED, True
    if delivered > 0:
        return Plan.STATUS_PARTIAL, False
    if tasked_quantity(plan) > 0:
        return Plan.STATUS_PRODUCING, False
    return Plan.STATUS_PENDING, False


def refresh_plan_status(plan, allow_regress_from_completed=True):
    """按现有记录重算并落库，返回重算后的状态。

    allow_regress_from_completed=False 用于派单侧：已完成的计划不应因为
    删掉任务单被拽回生产中，发货记录还在那里。
    """
    if plan is None:
        return None
    if (not allow_regress_from_completed
            and plan.completed_status == models.Plan.STATUS_COMPLETED):
        return plan.completed_status
    status, completed = derive_plan_status(plan)
    if (plan.completed_status, plan.completed) != (status, completed):
        plan.completed_status = status
        plan.completed = completed
        plan.save(update_fields=['completed_status', 'completed', 'update_time'])
    return status


def refresh_plans(plans, allow_regress_from_completed=True):
    for plan in plans:
        refresh_plan_status(plan, allow_regress_from_completed)
