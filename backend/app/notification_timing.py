"""Smart notification timing (final project).

Each patient picks a heads-up time: how many minutes of notice they need to get back to
the clinic (UserProfile.notify_lead_minutes). Whenever a queue changes, queue_store
estimates every waiting patient's wait the same way the API shows it (estimate_smart_wait)
and sends one "time to head over" notification once that estimate fits inside the
patient's heads-up time.
"""

# Notification.event_key for the heads-up. (entry_id, event_key) is unique, so each queue
# entry gets at most one, however many queue changes or restarts happen afterwards.
HEADS_UP_EVENT_KEY = "heads-up"


def heads_up_due(estimated_wait_minutes: int, lead_minutes: int) -> bool:
    """True once the estimated wait is at or below the patient's heads-up time.
    The patient at the front (estimate 0) always qualifies, since lead_minutes >= 1."""
    return estimated_wait_minutes <= lead_minutes


def heads_up_message(estimated_wait_minutes: int) -> str:
    if estimated_wait_minutes <= 0:
        return "You're next in line: time to head to the clinic."
    unit = "minute" if estimated_wait_minutes == 1 else "minutes"
    return f"About {estimated_wait_minutes} {unit} left: time to head to the clinic."
