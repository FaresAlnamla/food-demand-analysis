# Custom Skill Test Cases

These cases document expected routing and the procedure for repeating the tests. See [the manual Copilot test log](copilot_manual_test.md) for actual prompts, observations, screenshot links and operator-reported results.

## Manual Copilot verification procedure

1. Open the repository root in VS Code and sign in to GitHub Copilot. Select the Copilot agent harness. Use **Chat: Open Customizations** to check discovery of both project skills, both scoped instruction files and the root project instructions.
2. The operator completed Find Skills. Capture a replacement search screenshot if the course expects one, because the supplied file duplicates the instruction discovery image. The public search is documented in [Find Skills research](skill_research.md).
3. Run each relevant and unrelated prompt in its own fresh agent chat. Avoid naming the skill in the prompt or selecting its slash command, so the test measures automatic routing. Ask the agent to use repository code or generated results and avoid attaching raw CSVs.
4. Capture the skill reference, context or debug evidence for each case. For the two unrelated prompts, record that the target skill did not load. If the UI exposes no evidence, mark the test inconclusive.
5. Ask Copilot to review the validation logic in a Python source file and the promotion paragraph in the Markdown report. Confirm that the expected scoped rules appear in context and check the response against the data-handling and evidence requirements.
6. Record the date, VS Code/Copilot versions, harness, observed behavior and evidence in `docs/copilot_manual_test.md`. Adjust the skill description or scope only if a routing test shows a mismatch, then repeat the affected tests.


