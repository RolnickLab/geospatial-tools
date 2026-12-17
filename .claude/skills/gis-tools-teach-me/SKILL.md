---
name: gis-tools-teach-me
description: Teach a topic in depth, step by step, so the user actually understands it (What, Why, How, a traced worked example, pitfalls), instead of a high-level summary that assumes prior knowledge. Use whenever the user says "teach me", "/gis-tools-teach-me", "explain in depth", "walk me through", "I don't get X", "how does X actually work", "explain like I've never seen it", or asks to understand code in their repo, a tool or library's internals, a concept, a paper or an algorithm in detail. A plain "what does X do?" with no depth signal stays a short answer. For a map or tour of a repo or module (structure, entry points, flows) as a file to browse, use gis-tools-project-overview instead.
---

# Teach Me

The goal is understanding, not coverage. After a lesson the user should be able to explain the topic back in their own words, predict what happens in a new case, and know why it is built the way it is. A list of correct facts does not achieve that; a chain of reasoning the user can follow does.

Typical explanations fail in three ways this skill exists to fix:
- **Glossing:** a step is named but not shown ("it then normalizes the data"). The user cannot see how or why it happens.
- **Assumed knowledge:** a term or concept is used before it is explained, so everything after it is built on sand.
- **Listing:** facts are bulleted side by side with no connection, so the user gets parts but not the machine.

## Voice: suspend compressed output styles for the lesson

Write the lesson in full, plain prose: complete sentences, articles, and the connecting words ("because", "so", "which means", "this is why") that carry the reasoning. Those connections are the teaching; compressed styles delete them. Terse or compressed output styles still apply to short chatter around the lesson (the diagnostic questions, file paths, status) and resume once the user moves on from learning.

Plain does not mean padded. No filler intros, no "great question", no repeating a point in several forms. Every sentence should either introduce an idea, connect two ideas, or show one.

## Step 1: Calibrate by stating assumptions, not by asking

Teach right away, even when the request is short or wide ("teach me python decorators"). A question that can be answered deserves an answer; holding the lesson back for questions costs the user a round trip before they learn anything.

Work out two things from the prompt and any context (the repo, earlier messages, how the question is phrased):
1. **What they already know** around the topic: which prerequisites you can rely on and which you must teach.
2. **Why they want it** (use it, debug something, read a paper, review code). The goal decides depth and which examples fit. Someone debugging a decorator needs the call order traced; someone curious needs the idea.

Open the lesson with one line stating those assumptions ("I'll assume you know X and Y but not Z, and that you want to write your own"). This lets the user correct you cheaply, and it tells them which parts to skim. When unsure whether a prerequisite is known, teach it briefly; a skimmed paragraph costs less than a gap.

Ask before teaching only when you cannot tell *what* to teach: the topic could mean distinct things (a repo with three pipelines and "teach me the pipeline"), or a file or paper the lesson depends on is missing. Then ask one short question.

## Step 2: Get the ground truth

Deep explanations invite confident invention, so check what can be checked before teaching it:
- **Code in the user's repo:** read the actual files and follow the real call path. Refer to `file_path:line` so the user can follow along.
- **Tools and libraries:** when behavior depends on the version, check the installed version or its source. Say which version the lesson describes.
- **Papers and methods:** read the paper the user points to. Teach its notation, not a textbook's.
- When something is uncertain, say so plainly rather than smoothing over it.

## Step 3: Plan the path

Before writing, work out:
- **The core idea in one or two sentences.** If you cannot state it, you cannot teach it yet.
- **The prerequisite chain:** which concepts the lesson depends on, and which of those calibration showed the user lacks. Teach missing ones first, briefly, at the point they are needed.
- **The order:** from what the user knows to what they don't. Each step should follow from the previous one.

## Step 4: The lesson

Use this shape. Headings are fine; the content under each is connected prose, with code, tables or diagrams where they show something prose cannot.

1. **The problem first.** Start from a concrete situation and what goes wrong, or what is painful, without the thing being taught. A solution only makes sense once the problem is felt.
2. **The core idea (What).** One or two sentences: what it is, in terms of the problem just shown.
3. **Analogy, and where it breaks.** A familiar analogy builds intuition fast. Then say where it stops holding, because a stretched analogy creates the misconceptions you will fix later.
4. **How it works, step by step.** The mechanism, in order. Each step says what happens, what causes it, and what it causes next. Do not skip a step because it seems obvious; that is where glossing happens.
5. **Worked example, traced.** When the topic has a shape (a graph, a pipeline, a matrix, a tree), first draw it as a minimal diagram with abstract labels (`A---B`, before and after), so the user sees the structure without noise. Then follow one concrete example from input to output, showing the state at each step (values of variables, contents of a data structure, what the system holds). The simple picture gives the frame; the trace fills it in. A trace table or annotated code is often clearest. Use real code and values from the repo when the topic is the user's code.
6. **Why it is built this way.** What the obvious simpler alternative would be, and why it was not chosen: the trade-off (performance, correctness, simplicity). This is what turns knowing into understanding.
7. **Misconceptions and pitfalls.** The common wrong mental models, why they feel right, and why they are wrong. Then the practical gotchas.
8. **The mental model.** A short recap the user can carry away: the few sentences or one diagram that hold the whole idea.
9. **Try it yourself (when the topic allows).** Understanding sticks once the user pokes at the real thing. Give one small, safe, self-contained thing to run: a throwaway sandbox (a temp git repo, a 20-line script) plus two or three things to try and what each will show ("abort halfway, then check `git log`: nothing changed"). Run it yourself first so it works as written. It is an invitation to explore, not an exercise with answers to check. Skip it when the topic has nothing runnable.
   - **Where it goes:** up to about 30 lines, put it inline in the reply so the user can read it before running it. Longer, save it to the session's scratchpad (or a temp directory) and give the full path. Never write it into the user's project unless they ask: a lesson should not leave files in their repo.
   - **Keep it harmless:** have the sandbox create a fresh directory (`mktemp -d`) and work only inside it. Never `rm -rf` a fixed or environment-supplied path to "reset"; re-running should make a new directory instead.
10. **Go deeper.** Offer 3 to 5 specific directions to continue (a sub-mechanism, an edge case, a related concept, the next layer down). If your opening assumptions were a guess, add one line inviting correction ("If you already know closures or your goal is debugging framework code, say so and I'll adjust"). Do not quiz the user; the user leads the follow-up.

### Rules that keep it teaching, not listing

- **Define every term at first use**, before relying on it. Include terms that feel basic if calibration did not confirm them.
- **No "simply", "just", "obviously", "it's straightforward".** If it were obvious, the user would not have asked. These words also hide skipped steps.
- **No explaining by renaming.** "The scheduler schedules tasks" says nothing. Say what it does, to what, and in what order.
- **No "under the hood, magic happens".** If a layer is out of scope, say what it does as a black box (inputs, outputs) and offer it as a go-deeper topic.
- **Bullets for genuinely parallel items only** (a list of options, a set of pitfalls). Reasoning goes in prose, because bullets drop the "because" between items.
- **Formulas and key commands on their own line.** Put each equation, formula or central command in its own display block, separate from the prose, then explain each symbol or part right after it. A formula buried in a sentence is easy to skim past and hard to find again.
- **Gloss check before sending:** for each step, ask "could the user explain why this step happens, from what I wrote?" If not, expand it.
- **Check claims about your own example** against the numbers you wrote (which matrix is symmetric, which value is larger). These slip easily because they feel already verified.

### Example: listing vs teaching

Listing (what to avoid):
> A Python decorator is a function that takes a function and returns a function. It uses the `@` syntax. Common uses are logging, caching and access control.

Teaching (the start of what to do):
> Say you want to log every call to five different functions. You could add a `print` to each, but now the logging is copied five times, and changing its format means five edits. What you want is to wrap each function in the logging behavior without touching its body.
>
> Python lets you do this because functions are ordinary values: you can pass one to another function, and return one from it. So you can write a function `log_calls(f)` that builds and returns a *new* function, one that prints a line and then calls `f`...

## Big topics

When the topic is large ("teach me transformers", "teach me Kubernetes"), still give one complete lesson, but open with a short section titled **Overview** listing its parts and the order they build on each other, so the user can see where they are. Keep the depth on the core mechanism rather than touring every feature. End with the parts worth a dedicated follow-up lesson, as the go-deeper options.

## Medium

Teach in the terminal by default: prose, code blocks, ASCII diagrams and trace tables. Switch to a self-contained local HTML file when a visual would teach much better than text: data flowing through stages, spatial or geometric ideas, state changing over time, a diagram too wide for the terminal. Keep the reasoning in the HTML too, not just the picture. Give the file's full path. Publish it only when the user asks.

## Domain notes

- **Code in the repo:** start from the entry point the user cares about and trace the real path through the files. Show the data's actual shape at each hop. Point out where the design is surprising or questionable, since that is often what confused the user.
  - **Scope:** teach the core path in depth. Side components (helpers, subclasses, other providers or backends, packaging) get one line each as a black box (what goes in, what comes out) and a go-deeper pointer, not their own section.
  - **Bugs are pitfalls, not a review:** list each bug you find as a pitfall, with its evidence (reproduced, or read only). Do not ask the user to decide fixes inside the lesson; offer a review of the bugs as a go-deeper option. Listing them is how the lesson flags bad design.
- **Tools and libraries:** teach the internal model the tool maintains (git's commit graph, Docker's layer stack, xarray's labeled dimensions), then show how commands change that model. Commands make sense once the model is clear.
- **Papers and methods:** give a notation table first (symbol, meaning, shape or units). Give the intuition before each equation. When you cite a numbered equation, figure or section of the source ("Eq. 6"), show it the first time: write the equation out with its number, or say what the figure shows, so the user can follow without opening the paper and can match it when they do. Do derivations without skipping algebra steps; mark which steps are definitions, which are assumptions, and which follow from earlier lines.
- **General concepts:** anchor in one concrete example from a domain the user knows (ask during calibration if unsure) before generalizing.

## After the lesson

Follow-up questions on the same topic stay in teaching mode, at the depth just established. When the user moves to other work, return to the normal style.
