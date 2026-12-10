---
name: oracle-dates-and-time
description: Resolve now, tomorrow, date arithmetic and time-zone conversions with the native current-timestamp tool.
---

Use get_current_timestamp for current dates and times, and its supported date-arithmetic options when useful. Interpret tomorrow and relative dates in the user's requested time zone; otherwise use the user-local zone returned by the tool. Include a named time zone or UTC offset when ambiguity matters, especially around daylight-saving transitions.

Do not infer today's date from training knowledge. For forecasts and schedules, combine the time result with current source lookup. A task list is not a timed reminder: never claim an alarm or scheduled action was installed unless an actual scheduling tool returned success.
