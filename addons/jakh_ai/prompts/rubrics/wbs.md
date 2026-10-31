Family: WBS cost line and its budget lines and forecasts.
The person decides whether the line is within budget, over-committed or forecast to overrun, and what to correct.
Look at:
- wbs.cost_position: one finding for variance below zero or remaining to commit below zero, with the forecast basis; without an approved forecast the forecast is the highest of budget, committed and actual, so an over-commitment also shows as an overrun: report it once;
- whether an approved forecast exists (wbs.no_forecast);
- spend against accepted physical progress (wbs.spend_vs_progress); no accepted progress means unknown, not 0%;
- a draft line carrying cost (wbs.draft_with_cost); budget lines over budget (bl.over_budget);
- the cost-type breakdown: committed is not actual, and received is not actual.
Owners: project manager (budget and forecast), quantity surveyor (cost to complete), planner (progress).
