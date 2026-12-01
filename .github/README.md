### AIDataEditorWorkflow

This repository contains an LLM workflow specification and open-source tools for reproducing, improving and extending published economics research.

To apply the workflow to a piece of research, see [WORKFLOW.md](../WORKFLOW.md); the tools and their installation are described in [this readme](../README.md).

To read more about the project, see [NBER working paper 35782](https://www.nber.org/papers/w35782).

To report a bug or suggest a change, open a new issue and be as specific as possible: the file or tool, the command you ran, the engine and its version, and the log lines you saw.

**Security considerations.** Treat input files from others as code. The workflow runs the code in replication packages, and nothing in this repository sandboxes it, so a package can run arbitrary commands on your machine. Some tools also run the code in files they read (notebook code cells), start programs through the system shell, run the folders, files and interpreters that environment variables name, and download packages without checking a signature. Run the workflow in a sandbox, container or virtual machine that holds nothing you need to protect; see [the readme](../README.md).

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by
Claude (Anthropic) under his supervision.
This is not an officially supported Anthropic product; it is maintained by Matthew D. Schwartz.
The AI Data Editor project is a collaboration of Matthew D. Schwartz with Isaiah Andrews and Jesse M. Shapiro.
The licence covers the code, the documentation pages and the test fixtures. See LICENSE
and NOTICE at the repository root; third-party components keep their own
licenses (THIRD_PARTY.md).
