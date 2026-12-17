"""Shared modules for matching decompilation. docs/shared-tooling.md has the rules.

    problem    the interface between the two halves below
    solve      one open function from body to result      search and compile together
    search/    climb, template, population, driver        no compiler, no file format
    unset      refuse versions that read unset locals     C text only
    x86/       alignment and score                        no project
    formats/   strict readers                             bytes in, records out
    compile/   batched compilers behind problem.Problem
    integrity  has a project's copy been edited

Nothing here reads a project's configuration or writes a project's file, and nothing here accepts a match.
Search proposes, the project's own gate decides.
"""
