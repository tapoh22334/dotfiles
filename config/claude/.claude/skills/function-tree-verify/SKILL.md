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

### 2. Inventory every element bottom-up

List every element the user can meet: each page, section, sentence, image,
link, label, option, default value, error message, file. For a large work,
split the inventory by subtree and hand each part to a subagent with the
tree from step 1 (see Delegation). "Every" is literal: the inventory is the
coverage proof.

### 3. Map each element to the tree and fill the ledger

Produce the ledger, one row per element. This table is the deliverable; the
findings come from it.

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

Repeat the checks at every level: the root against its interactions, each
mid node against its children, each element against its parent.

A finding that proposes **adding** something must name the function it
realizes. An addition that traces to no node is scope creep. Report it as a
question to the owner, not as a fix.

### 5. Cross-cutting properties

List the properties that span the work, such as tone, typography, color,
accessibility, performance, privacy, language and brand voice. Verify each
across all elements. Hand them to the existing reviewers:

| Property | Delegate to |
|---|---|
| Screen design and usability | `product-design-reviewer` agent, with screenshots at the main device widths |
| Brand voice (over- and under-statement) | `brand-reviewer` agent |
| Japanese wording and style | `ja-review` skill |
| Code correctness and practice | `code-practice-reviewer` agent, or `code-review` |
| Whether a use case is real | `usecase-review` skill |

Those reviewers check properties. They do not place elements in the tree, so
they do not replace steps 1 to 4.

## Delegation

For a work with more than about 40 elements, fan out:

1. You write the tree (step 1). It is the shared reference, and it must be
   one mind's view.
2. One subagent per subtree inventories and maps its elements (steps 2 and 3).
   Give each one the whole tree, its subtree, and the ledger format.
3. One subagent per cross-cutting property (step 5), in parallel.
4. You merge the ledgers and run DUPLICATE, UNREALIZED and COMBINED across
   subtrees yourself. These checks need the whole ledger and are lost when
   each subagent sees only its own part.

## Output

1. The tree, root to leaves, as a nested list.
2. The ledger, every element.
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
- After fixing, re-run steps 3 and 4 on the changed subtrees, and re-run the
  cross-cutting reviewers whose property the change touches.

## Common mistakes

| Mistake | What happens |
|---|---|
| Building the tree from the spec or the element list | Every element the spec named looks justified, and orphans pass |
| Accepting a tree node because the plan lists it | The node is never questioned, so everything under it passes with a borrowed reason |
| Copying the plan's reason into the ledger | The reason column is full and proves nothing. Write the loss for the person at that point |
| Checking each element only against its parent | A line that belongs to a real function but repeats the footer, or serves a visitor who is not at that point, passes |
| Calling two elements distinct because they sit in different places | Position alone is not a need. Ask whether the person at each place needs it and has no other route |
| Listing only problems | No proof that the rest was checked. The ledger is the proof |
| Checking elements one by one | Contradictions between siblings (COMBINED) and repeated functions (DUPLICATE) are invisible |
| Proposing additions without a parent function | The work grows with things nobody can explain later |
| Treating property reviews as the verification | Wording, design and code can all pass while an element has no reason to exist |
