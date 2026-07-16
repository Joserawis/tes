import config


def get_job(level: int) -> dict:
    level = max(0, min(level, len(config.JOBS) - 1))
    return config.JOBS[level]


def get_next_job(level: int) -> dict | None:
    if level + 1 < len(config.JOBS):
        return config.JOBS[level + 1]
    return None


def calc_job_level(work_count: int) -> int:
    level = 0
    for job in config.JOBS:
        if work_count >= job["works_needed"]:
            level = job["id"]
    return level


def format_time(seconds: float) -> str:
    seconds = int(seconds)
    if seconds <= 0:
        return "siap!"
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    parts = []
    if hours:
        parts.append(f"{hours}j")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}d")
    return " ".join(parts)


def is_admin(user_id: int, member=None) -> bool:
    if user_id in config.ADMIN_IDS:
        return True
    if member and getattr(member, "guild_permissions", None):
        return member.guild_permissions.administrator
    return False
