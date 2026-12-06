import os
from functools import lru_cache
from datetime import datetime
from zoneinfo import ZoneInfo
from supabase import create_client

MAX_GLOBAL_CALLS_PER_DAY = 30
MAX_SESSION_CALLS_PER_DAY = 10


class UsageLimitReached(Exception):
    pass


@lru_cache(maxsize=1)
def get_supabase_client():
    """Service-role client is used only for the server-side quota RPC."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for quota protection.")
    return create_client(url, key)


def reserve_api_call(session_state):
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    if session_state.get("quota_date") != today:
        session_state["quota_date"] = today
        session_state["session_calls"] = 0
    if session_state.get("session_calls", 0) >= MAX_SESSION_CALLS_PER_DAY:
        return False
    result = get_supabase_client().rpc("reserve_daily_call", {"p_limit": MAX_GLOBAL_CALLS_PER_DAY}).execute()
    if result.data is not True:
        return False
    session_state["session_calls"] += 1
    return True
