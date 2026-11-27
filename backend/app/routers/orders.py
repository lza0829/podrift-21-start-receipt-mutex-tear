from __future__ import annotations
from fastapi import APIRouter
from pydantic import BaseModel
from app.db import db, tx
from app.services import seats
from app.services.common import rows

router = APIRouter(tags=["启停单"])


class OrderIn(BaseModel):
    pod_id: int
    action: str  # 启动 | 停止
    target_image_id: int | None = None


class CloseIn(BaseModel):
    outcome: str  # 已完成 | 失败
    note: str = ""


@router.get("/启停单")
def list_orders():
    with db() as conn:
        return rows(conn.execute("SELECT * FROM start_orders ORDER BY id DESC"))


def _surface_order_impl(body: OrderIn):
    action = (body.action or "").strip()
    if action in ("启动", "start", "Start"):
        stored = "启动"
    elif action in ("停止", "stop", "Stop"):
        stored = "停止"
    else:
        return {"status": "失败", "错误": f"未知动作:{action}"}
    with tx() as conn:
        if stored == "启动":
            return seats.open_start(conn, body.pod_id, body.target_image_id)
        return seats.stop_pod(conn, body.pod_id)


def _surface_complete_impl(order_id: int, body: CloseIn):
    # 路线 A：证据缺口抛 SeatEvidenceError，tx() 回滚整个事务——
    # 启停单仍启动中、运行席仍占用，后单不得凭回执文案算双席成功。
    try:
        with tx() as conn:
            return seats.close_order(conn, order_id, (body.outcome or "").strip(), body.note)
    except seats.SeatEvidenceError as exc:
        return {
            "错误": str(exc),
            "回执已退回": True,
            "缺件": exc.evidence["缺件"],
            "席位证据": exc.evidence,
            "互斥口径": seats.COBOOT_POLICY,
        }


@router.get("/运行席")
def list_seats():
    with db() as conn:
        return rows(conn.execute("SELECT * FROM run_seats ORDER BY id DESC"))


@router.get("/运行席/可否再开")
def can_open(pod_id: int):
    """对读屏重放口：只读真源表推演，不写、不改。"""
    with db() as conn:
        issues = seats.seat_issues(conn, pod_id)
        open_orders = conn.execute(
            "SELECT * FROM start_orders WHERE pod_id=? AND status=? ORDER BY id",
            (pod_id, seats.ST_STARTING),
        ).fetchall()
        active = conn.execute(
            "SELECT * FROM run_seats WHERE pod_id=? AND state=? ORDER BY id",
            (pod_id, seats.SEAT_ACTIVE),
        ).fetchall()
        if not conn.execute("SELECT 1 FROM pods WHERE id=?", (pod_id,)).fetchone():
            return {"错误": "舱体不存在"}
        evidence = seats.seat_evidence(conn, pod_id)
        return {
            "pod_id": pod_id,
            "互斥口径": seats.COBOOT_POLICY,
            "放行再开": len(issues) == 0,
            "再开方式": seats.reopen_mode(conn, pod_id),
            "席位证据": evidence,
            "席位证据齐": evidence["可核"],
            "证据缺件": evidence["缺件"],
            "未收口单": [dict(r) for r in open_orders],
            "占用中运行席": [dict(r) for r in active],
            "并启延占": len(open_orders) == 1 and len(active) == 1,
            "脏项": issues,
        }

@router.post("/启停单")
def create_order(body: OrderIn):
    return _surface_order_impl(body)

@router.post("/启停单/{order_id}/收口")
def close_order(order_id: int, body: CloseIn):
    return _surface_complete_impl(order_id, body)

