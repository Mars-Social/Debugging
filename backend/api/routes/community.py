import logging
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DebuggingEngine.CommunityRouter")

router = APIRouter(
    prefix="/api/v1/community",
    tags=["Community & Social Trading"],
    responses={404: {"description": "Nuk u gjet"}},
)


def get_initials(name: str) -> str:
    parts = name.strip().split()
    if not parts:
        return "U"
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return parts[0][:2].upper()


_mock_posts = [
    {
        "id": 1,
        "author": "CryptoMaster_KS",
        "avatar": "CK",
        "symbol": "BTC/USDT",
        "bias": "BULLISH",
        "content": "SMC Order Block retest në kohën 4H. Duke pritur për një lëvizje impulsive sipër.",
        "likes": 14,
        "comments": 4,
        "shares": 2,
        "timeAgo": "2h ago",
        "timestamp": "2026-11-14T10:00:00Z",
    },
    {
        "id": 2,
        "author": "AlphaTrader",
        "avatar": "AT",
        "symbol": "ETH/USDT",
        "bias": "BEARISH",
        "content": "Fair Value Gap u testua dhe u refuzua. Kujdes me pozicionet Long tani.",
        "likes": 8,
        "comments": 2,
        "shares": 1,
        "timeAgo": "1h ago",
        "timestamp": "2026-11-14T11:30:00Z",
    },
]

_next_post_id = 3

_mock_leaderboard = [
    {
        "rank": 1,
        "username": "CryptoMaster_KS",
        "win_rate": "84.5%",
        "pnl": "+$14,250",
        "discipline_score": 96.0,
        "badge": "Elitë",
    },
    {
        "rank": 2,
        "username": "SMC_Sniper",
        "win_rate": "78.2%",
        "pnl": "+$9,800",
        "discipline_score": 92.5,
        "badge": "Pro",
    },
    {
        "rank": 3,
        "username": "AlphaTrader",
        "win_rate": "71.0%",
        "pnl": "+$6,400",
        "discipline_score": 89.0,
        "badge": "Master",
    },
]


class PostCreate(BaseModel):
    author: str = Field(..., min_length=2, max_length=50)
    symbol: str = Field(..., min_length=2, max_length=20)
    bias: str = Field(..., min_length=2, max_length=20)
    content: str = Field(..., min_length=5, max_length=500)


class DisciplineCalculateRequest(BaseModel):
    trades_executed: int = Field(..., ge=0)
    stop_loss_respected: int = Field(..., ge=0)
    over_leverage_count: int = Field(..., ge=0)
    planned_trades_followed: int = Field(..., ge=0)


@router.get("/feed", summary="Merr feed-in (Frontend compatibility)")
@router.get("/posts", summary="Merr listën e postimeve")
async def get_community_posts():
    return {
        "status": "success",
        "count": len(_mock_posts),
        "posts": _mock_posts,
    }


@router.post("/feed", status_code=status.HTTP_201_CREATED, summary="Krijo postim (Frontend compatibility)")
@router.post("/posts", status_code=status.HTTP_201_CREATED, summary="Krijo postim të ri")
async def create_community_post(post: PostCreate):
    global _next_post_id
    try:
        now_iso = datetime.now(timezone.utc).isoformat()
        author_name = post.author.strip()
        new_post = {
            "id": _next_post_id,
            "author": author_name,
            "avatar": get_initials(author_name),
            "symbol": post.symbol.upper().strip(),
            "bias": post.bias.upper().strip(),
            "content": post.content.strip(),
            "likes": 0,
            "comments": 0,
            "shares": 0,
            "timeAgo": "Just now",
            "timestamp": now_iso,
        }
        _next_post_id += 1
        _mock_posts.insert(0, new_post)
        return {
            "status": "success",
            "message": "Postimi u krijua me sukses.",
            "post": new_post,
        }
    except Exception as e:
        logger.error(f"Gabim gjatë krijimit të postimit: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/posts/{post_id}/like", summary="Pëlqe një postim")
async def like_community_post(post_id: int):
    for item in _mock_posts:
        if item["id"] == post_id:
            item["likes"] = int(item.get("likes", 0)) + 1
            return {
                "status": "success",
                "post_id": post_id,
                "likes": item["likes"],
            }
    raise HTTPException(status_code=404, detail="Postimi nuk u gjet.")


@router.get("/leaderboard", summary="Merr leaderboard")
async def get_leaderboard():
    return {
        "status": "success",
        "leaderboard": _mock_leaderboard,
    }


@router.post("/discipline/calculate", summary="Llogarit disiplinën")
async def calculate_discipline(data: DisciplineCalculateRequest):
    if data.trades_executed == 0:
        return {
            "status": "success",
            "discipline_score": 100.0,
            "badge": "Fillestar",
            "stop_loss_adherence": 100.0,
            "over_leverage_penalties": 0,
            "metrics": {
                "stop_loss_adherence": 100.0,
                "stop_loss_adherence_pct": 100.0,
                "plan_adherence": 100.0,
                "over_leverage_penalties": 0,
                "over_leverage_violations": 0,
                "badge": "Fillestar",
                "tier": "Pa tregti aktive",
            },
        }

    total_trades = max(1, data.trades_executed)
    sl_adherence = min(100.0, (data.stop_loss_respected / total_trades) * 100.0)
    plan_adherence = min(100.0, (data.planned_trades_followed / total_trades) * 100.0)
    leverage_penalty = data.over_leverage_count * 5.0

    raw_score = (sl_adherence * 0.5) + (plan_adherence * 0.5) - leverage_penalty
    final_score = max(0.0, min(100.0, round(raw_score, 2)))

    badge = "Elite" if final_score >= 90 else ("Pro" if final_score >= 75 else "Stable")

    return {
        "status": "success",
        "discipline_score": final_score,
        "badge": badge,
        "stop_loss_adherence": round(sl_adherence, 1),
        "over_leverage_penalties": data.over_leverage_count,
        "metrics": {
            "stop_loss_adherence": round(sl_adherence, 1),
            "stop_loss_adherence_pct": round(sl_adherence, 1),
            "plan_adherence": round(plan_adherence, 1),
            "over_leverage_penalties": data.over_leverage_count,
            "over_leverage_violations": data.over_leverage_count,
            "badge": badge,
            "tier": "Aktiv",
        },
    }
