# Source Structure

!!! abstract "Source Structure"
    The folders and files of `target_projects/{PROJECT}/` now. This page changes with the source, so the local LLM writes it again after a change.
    [Target Framework](target-framework.md) · [Test Configuration](test-configuration.md)

## Current Files

Only the part between the two `local-llm` comments in this file is replaced:

<!-- local-llm:start -->
| Folder or file | What it does | Changed in (commit) |
|---|---|---|
| `{VALUE}` | {VALUE} | `{VALUE}` |
<!-- local-llm:end -->

??? tip "Local LLM: update the current files"
    An AI agent gives this text to the local LLM with `ask_local_llm`, together with the output of the two Git commands and the main source files. **Check the answer before you copy it here.**

    ```text
    Use only the output of `git ls-files`, of `git log -1 --format=%h -- <path>`, and the source files given here.
    Fill in a Markdown table: Folder or file | What it does | Changed in (commit).
    Write "unknown" if the input does not say it.
    ```

[Next: Test Configuration](test-configuration.md)
