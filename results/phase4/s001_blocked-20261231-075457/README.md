# Failed attempt: gate run 2 (s001_blocked), stopped at the first goal

Code: 273b1d2. Kept as it ran, failures included (`run.txt`).

The survey never drove: asking the planner for the first path, it got no goal response within
60 s of wall time and raised (`run.txt`: "RuntimeError: no answer within 60 s of wall time").
The planner had received the request; its log (launch.log, not committed) has, 2 s after the
survey started:

    [planner_server-14] [WARN] [1798692927.048254237] [planner_server.rclcpp_action]: Failed
    to send goal response b10459545bd4dfba5ef52f5f9ca9a57 (timeout): client will not receive
    response, at ./src/rmw_response.cpp:154

Fast DDS dropped the response because the server had not yet discovered the client's reader for
it: a discovery race, not a fact about the warehouse. The coverage (0/90) and perception
(0/110) figures here only record that nothing was driven. The navigator now sends a goal again
when its response is lost (up to 4 sends, 15 s of wall time each), and the survey reports how
often that happened (`lost_goal_responses`); the gate run was then repeated.
