---
name: prueba-como-usuario
description: Testing a change as a user would, one acceptance criterion at a time, and leaving one screen per step at each width and theme with the checks that need no judgement. Use it on every change that alters a screen a person sees, before the change is integrated.
---

# Testing as a user, with screens

A change that alters a screen is not done when its tests pass: it is done when a person can do what each
acceptance criterion promises, at the widths and in the themes people use. This skill turns each criterion into
the steps a user takes, takes one screen per step, and runs the checks a machine can run without judgement. What
looks wrong but passes those checks stays for the person who looks at the screens.

## When

- Every change that alters a page or screen a person sees, before it is integrated.
- When someone says a screen "breaks on the phone" or "cannot be read in dark mode": write the steps that show it.

## Steps

1. **Read the criteria** of the work item. For each one that a user sees, write down what the user does and what
   must be on the screen afterwards. A criterion no user sees (a log line, a file format) is out of this skill.
2. **Write the steps file**, one block per criterion: `open` a page, `click`, `type`, `wait_for` what appears,
   `expect_visible` what the criterion promises, and `capture` the screen. Name elements by stable selectors (an
   `id` or a `data-` attribute), not by position. The format is in the helper's own header.
3. **Run the screens helper**, `pantallas`, in the kit's folder for the project's language. It runs each criterion
   at 1440, 1024 and 390 px, in light and dark, writes the screens and a one-page report to
   `generated/pantallas/<work item>/` (outside version control) and fails when a check fails. If the project's
   language has no such folder, follow the same steps with the project's own browser tooling.
4. **Look at the screens.** Open the report and look at every screen, the failed ones first. The checks catch
   what is structural; a misaligned block, a wrong word or an ugly page passes them.
5. **Report in the pull request**: one line per criterion, passed or failed, what was checked, and the report's
   path. A failed check is fixed by whoever builds, then the helper runs again.

## What the helper checks

| Check | Fails when |
|---|---|
| `overflow` | the page scrolls sideways at a capture |
| `console` | the browser logged an error since the criterion began |
| `visible` | the promised element is missing, hidden or has an empty box |
| `in-viewport` | the element sticks out of the window's width |
| `text-cut` | the element clips its own text |
| `contrast` | its text is under 4.5:1 against the background colours behind it, down to the page's own canvas (the steps file may raise it) |
| `wait_for`, `step` | something never appeared, or a step could not run |

## What it does not do

- It does not compare pixels against a stored picture: that breaks on fonts and anti-aliasing between machines.
- It does not judge whether the page is good: that is `ux-ui`.
- It does not see a background image or gradient behind text, content a page hides with `overflow: hidden` unless
  a step names that element, or a console error that comes after the last capture. Those are for the person who
  looks at the screens.
- It does not install anything. A browser and its driver in a project are an installation, an external effect:
  they go in the project's proposal and are authorized there, never assumed.

## Errors not to repeat

- A criterion with no `capture`: nobody sees what the user would see.
- A screen at 390 px taken by shrinking the window of a browser without a window: it does not go below about
  500 px. Set the width as the page's viewport, as the helper does, and check the screen is as wide as named.
- A report that says passed while nobody opened the screens.
