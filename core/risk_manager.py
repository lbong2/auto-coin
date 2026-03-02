"""리스크 관리 모듈 - 포지션 사이징, 손실 한도 체크"""

from dataclasses import dataclass

from config import settings


@dataclass
class RiskCheck:
    allowed: bool
    reason: str = ""


def calc_position_size(balance: float, atr: float) -> float:
    """ATR 기반 포지션 크기 계산 (ETH 수량)

    포지션 크기 = (잔고 × 리스크비율) / (ATR × SL배수)
    최소 주문 수량 미달 시 최소 수량 반환, 그래도 마진 부족이면 0
    """
    if atr <= 0:
        return 0.0

    risk_amount = balance * settings.RISK_PER_TRADE
    sl_distance = atr * settings.ATR_SL_MULTIPLIER
    qty = risk_amount / sl_distance

    # 최소 주문 수량 체크
    if qty < settings.MIN_ORDER_QTY:
        qty = settings.MIN_ORDER_QTY

    return round(qty, 4)


def check_daily_loss(daily_pnl: float, balance: float) -> RiskCheck:
    """일일 손실 한도 체크"""
    max_loss = balance * settings.MAX_DAILY_LOSS
    if daily_pnl <= -max_loss:
        return RiskCheck(False, f"일일 손실 한도 도달: {daily_pnl:.2f} USDT")
    return RiskCheck(True)


def check_consecutive_losses(recent_results: list[bool]) -> RiskCheck:
    """연속 손실 체크. recent_results: 최근 거래 결과 리스트 (True=이익, False=손실)"""
    if len(recent_results) < settings.MAX_CONSECUTIVE_LOSSES:
        return RiskCheck(True)

    last_n = recent_results[-settings.MAX_CONSECUTIVE_LOSSES:]
    if all(not r for r in last_n):
        return RiskCheck(False, f"{settings.MAX_CONSECUTIVE_LOSSES}연패 - 매매 중단")
    return RiskCheck(True)


def check_max_drawdown(balance: float, peak_balance: float) -> RiskCheck:
    """최대 드로다운 체크"""
    if peak_balance <= 0:
        return RiskCheck(True)

    drawdown = (peak_balance - balance) / peak_balance
    if drawdown >= settings.MAX_DRAWDOWN:
        return RiskCheck(False, f"최대 드로다운 도달: {drawdown:.1%}")
    return RiskCheck(True)


def validate_entry(
    balance: float,
    peak_balance: float,
    daily_pnl: float,
    recent_results: list[bool],
) -> RiskCheck:
    """진입 전 모든 리스크 조건 검증"""
    for check_fn, args in [
        (check_daily_loss, (daily_pnl, balance)),
        (check_consecutive_losses, (recent_results,)),
        (check_max_drawdown, (balance, peak_balance)),
    ]:
        result = check_fn(*args)
        if not result.allowed:
            return result
    return RiskCheck(True)
