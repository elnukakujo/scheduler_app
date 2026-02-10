# scheduler_app

## Potential agents for v1

1. Parse Natural Language → Structured Task ⭐ ESSENTIAL

Input: "Review Sarah's PR tomorrow afternoon, probably 90 mins"
Output: {title: "Review Sarah's PR", deadline: "2026-02-11 14:00", duration: 90}
Why: Immediate value, no data needed, uses LLM's general knowledge

2. Task Breakdown ⭐ ESSENTIAL

Input: Large task description
Output: 3-7 actionable subtasks with estimates
Why: LLM has general knowledge about task complexity
Example: "Build REST API" → design schema, implement endpoints, write tests, etc.

3. Duration Estimation (Knowledge-Based) ⭐ RECOMMENDED

Uses LLM's general knowledge about task types
"Code review typically takes 30-60 minutes"
"Writing unit tests for 3 functions: ~45 minutes"
Why: Reasonably accurate even without your personal history

4. Natural Query Interface ⭐ ESSENTIAL

"What should I work on next?"
"Show me all high-priority tasks"
Converts natural language to database queries
Why: Makes CLI much more user-friendly from day 1

5. Priority Suggestion (Rule-Based + LLM) ⭐ RECOMMENDED

Analyzes: deadline proximity, description keywords, dependencies
No historical data needed - uses urgency + importance heuristics
Why: Helps users even on first task