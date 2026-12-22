---
name: function-tree-verify
description: Use when a work built from zero (a site, app, CLI, video, document, product) is about to be called done, published, or handed over, and every level, viewpoint and element must be shown to have a reason — 0-1 の検証 / 全要素に理由があるか / 機能の木 / 直交・凝集 / 要らない要素がないか / 抜けている機能がないか / 公開前に全部検証して / verify the whole work / is every element justified. Also when a review found surface problems but nobody asked what each element is FOR, or when an element was added because a spec listed it.
---

# Function-tree verification

A work is a tree of functions. The root is what the work does for the people
and systems it meets. Each node below it is a function that serves its parent.
The leaves are concrete elements: a sentence, an image, a link, a flag, a
default, a color. Some functions exist only when siblings combine (a headline
plus the image under it tells the visitor what the place is). Some properties
belong to no branch and run across all of them (tone, type, accessibility,
weight, privacy).

A work is verified when **every element is placed in the tree with a reason**,
the tree's functions are each realized exactly once, and the cross-cutting
properties hold everywhere. Checking the work against its spec is not enough:
a spec that lists elements ("a link to Projects") lets an element in without
ever asking what it is for.

Checking each element against its parent is not enough either. An element can
belong to a real function and still be wrong for the whole: the function is
already served elsewhere, the person standing where the element sits does not
need it, or the parent function itself has no reason to be in this work. Every
check looks in three directions:

- **Up:** does the parent function have a reason, traced to the root?
- **Across:** what else in the whole work realizes the same function?
- **Along the path:** who stands at this point, and what do they need here?

A work also has a **structure**: the work holds components, and components
hold child elements. A site holds pages, a page holds sections, a section
holds sentences and links. A CLI holds commands, a command holds flags and
output lines. A document holds chapters, sections and paragraphs. Functions
are allocated at every structural level, not only at the leaves. Two pages can
carry the same function while every paragraph on them has a real reason. That
duplication exists only at the page level, so a ledger that maps each leaf
straight to a function never sees it. Verify each structural level in turn,
from the top, and compare a node only with its siblings at the same level.

## The procedure

### 1. Build the tree top-down from the intent, not from the spec

Read the brief or purpose. Write the root as interactions: who or what meets
the work, in what situation, and what changes for them. Decompose each into
the functions that must hold for it, down to where a single element could
realize a function. Write this tree **before** inventorying the work, so the
tree is not shaped by what happens to exist.

If the purpose is not written anywhere, derive it from the strongest evidence
available (the brief, decisions, the owner's words) and mark it as assumed.

### 1b. Verify the tree against the root

Before mapping any element, check every node of the tree. For each node, write
which root interaction requires it and what that person lacks if this work
does not do it. A node lifted from a plan, a use-case table or a research note
without that answer is UNREASONED at the tree level, and every element under
it is in question.

Ask also whether **this work** is the place for the function. A visitor who
arrived from a channel already has that channel; "send them back to it" is
not something the work owes them.

### 2. Inventory the structure, level by level

List the components the work is made of (pages, commands, chapters, screens),
then the children of each, down to every element the user can meet: each
section, sentence, image, link, label, option, default value, error message,
file. Keep the nesting; the levels are what step 3 checks. For a large work,
split the inventory by subtree and hand each part to a subagent with the tree
from step 1 (see Delegation). "Every" is literal: the inventory is the
coverage proof.

### 3a. Allocate functions to components (allocation table)

Before any element is mapped, give every function in the tree one owning
component at the top structural level. Repeat for each level below that has
more than one sibling (the sections of a long page, the subcommands of a
command).

| function | owner (component) | why there: who arrives there needing it | other components that realize it | verdict for each other component |
|---|---|---|---|---|

- `owner`: exactly one component. Pick the one where the person who needs
  the function arrives.
- `other components that realize it`: search every component in the whole
  work at this level, even when the verification is scoped to a few
  components. Read what each component actually says or does, not only the
  function names the plan gave it.
- `verdict for each other component`: OK only when the person at that
  component needs the function there and cannot reach the owner from where
  they stand. Otherwise DUPLICATE: the other component repeats what the owner
  does. A component that has some need of its own is not cleared by it; each
  function it carries is judged on its own row.
- **Two functions are one** when the same sentence, link or element could
  realize either one without the reader noticing the swap ("what the activity
  makes, by work" and "what each work is" are one function while there are
  two works). Merge them into one row before allocating; different names in
  the plan do not make them different.
- Settle this table first. It decides the children: a paragraph that realizes
  a function owned by another component is DUPLICATE even though the function
  is real.

### 3b. Map each element to the tree and fill the element ledger

Produce the element ledger, one row per element. This table and the
allocation table are the deliverable; the findings come from them. The parent
function of an element is a function its component owns (3a). An element
that realizes a function owned by another component is misplaced: record
DUPLICATE if the owner realizes it, otherwise MIXED.

| id | element (where) | who is here, needing what | function it realizes | parent function | if removed, who loses what | what else realizes it | verdict |
|---|---|---|---|---|---|---|---|

- `who is here, needing what`: the person (or system) at this point of the
  path and what they need at this moment. Name the point: the first screen of
  the top page, the end of a project page, an error message.
- `function it realizes`: one function. If you need two, the element mixes
  functions — record MIXED.
- `if removed, who loses what`: the concrete loss for the person in the
  second column. This is the reason column. "The spec says so" or a sentence
  copied from the plan is not an answer. If you cannot name a loss, the
  element is ORPHAN even when its parent function is real.
- `what else realizes it`: every other element in the whole work that serves
  the same function, wherever it is. If one of them already serves the person
  in the second column, the loss is not real: record DUPLICATE. "Already
  serves" means the person can use it from where they stand. A header that
  has scrolled out of sight at the end of a long page does not serve the
  reader there.
- `verdict`: OK or one of the finding codes below.

### 4. Run the checks

| Code | Check | How to find it |
|---|---|---|
| ORPHAN | Element traces to no function, or removing it costs the person at its point nothing | Ledger row with an empty or invented parent, or an empty "if removed" |
| DUPLICATE | Two elements realize the same function for the same need | Group ledger rows by function. Different positions are distinct only when the person at each position has a different need that the other element cannot reach |
| MIXED | One element realizes unrelated functions | Ledger row that needs two functions |
| UNREALIZED | A function in the tree has no element | Tree node with no ledger row |
| UNREASONED | An element or choice (default, order, size, color, wording) has no reason | Empty or circular `reason` |
| COMBINED | A function that exists only when elements combine is broken (contradicting dates, a headline whose image is below the fold, a default that defeats an option) | Walk each parent node and check its children together, not one by one |
| CROSSCUT | A cross-cutting property fails somewhere | Check each property across all elements (see below) |
| CONFLICT | An element works against the root (a default that destroys what the root protects) | Compare each element's effect with the root's interactions |

Repeat the checks at every level of both trees, top level first: the root
against its interactions, each component against its sibling components, each
element against its component and its siblings. Fix a finding at the highest
level where it appears; the levels below follow from it.

A finding that proposes **adding** something must name the function it
realizes. An addition that traces to no node is scope creep. Report it as a
question to the owner, not as a fix.

### 5. Cross-cutting properties

List the properties that span the work, such as tone, typography, color,
accessibility, performance, privacy, language and brand voice. Verify each
across all elements. Hand them to the existing reviewers:

| Property | Delegate to |
|---|---|
| Screen design and usability | `design-lenses` skill, screen stage, with screenshots at the main device widths (its depth table says which reviewers run) |
| Brand voice (over- and under-statement) | `brand-reviewer` agent |
| Japanese wording and style | `ja-review` skill |
| Code correctness and practice | `code-practice-reviewer` agent, or `code-review` |
| Whether a use case is real | `usecase-review` skill |

Those reviewers check properties. They do not place elements in the tree, so
they do not replace steps 1 to 4.

## Delegation

For a work with more than about 40 elements, fan out:

1. You write the tree (step 1) and the allocation table (step 3a). They are
   the shared reference, and they must be one mind's view.
2. One subagent per subtree inventories and maps its elements (steps 2 and 3b).
   Give each one the whole tree, its subtree, and the ledger format.
3. One subagent per cross-cutting property (step 5), in parallel.
4. You merge the ledgers and run DUPLICATE, UNREALIZED and COMBINED across
   subtrees yourself. These checks need the whole ledger and are lost when
   each subagent sees only its own part.

## Output

1. The tree, root to leaves, as a nested list.
2. The allocation table, then the element ledger, every element.
3. Findings ordered by severity. Each finding gives the code, the element id,
   the function involved, what to do (remove, merge, split, realize, give a
   reason), and whether the fix needs the owner.
4. Coverage: how many elements the inventory found, how many rows the ledger
   has, which cross-cutting properties were checked and by whom.

## Fixing

When asked to fix as well as verify:

- Fix ORPHAN, DUPLICATE, MIXED and CROSSCUT directly. These are removals,
  merges and splits that the tree already justifies.
- For UNREALIZED and CONFLICT, fix only when the realization is evident from
  the tree. When it needs a fact or a choice only the owner has, list it for
  the owner.
- After fixing, re-run steps 3a, 3b and 4 on the changed subtrees, and re-run the
  cross-cutting reviewers whose property the change touches.

## Common mistakes

| Mistake | What happens |
|---|---|
| Building the tree from the spec or the element list | Every element the spec named looks justified, and orphans pass |
| Accepting a tree node because the plan lists it | The node is never questioned, so everything under it passes with a borrowed reason |
| Copying the plan's reason into the ledger | The reason column is full and proves nothing. Write the loss for the person at that point |
| Checking each element only against its parent | A line that belongs to a real function but repeats the footer, or serves a visitor who is not at that point, passes |
| Mapping every leaf straight to a function | Two pages that carry the same function pass, because each paragraph on them has a reason |
| Comparing an element with elements on other components when the components overlap | The overlap is judged as two sentences, and passes or fails on wording instead of on which component owns the function |
| Clearing a component because it has one need of its own | The functions it repeats from other components pass with it |
| Keeping two plan functions apart because their names differ | Two pages say the same thing under different labels, and each looks justified |
| Searching "what else realizes it" only inside the scope | A duplicate on a page outside the scope is never seen |
| Calling two elements distinct because they sit in different places | Position alone is not a need. Ask whether the person at each place needs it and has no other route |
| Listing only problems | No proof that the rest was checked. The ledger is the proof |
| Checking elements one by one | Contradictions between siblings (COMBINED) and repeated functions (DUPLICATE) are invisible |
| Proposing additions without a parent function | The work grows with things nobody can explain later |
| Treating property reviews as the verification | Wording, design and code can all pass while an element has no reason to exist |
