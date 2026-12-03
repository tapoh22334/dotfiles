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

## The procedure

### 1. Build the tree top-down from the intent, not from the spec

Read the brief or purpose. Write the root as interactions: who or what meets
the work, in what situation, and what changes for them. Decompose each into
the functions that must hold for it, down to where a single element could
realize a function. Write this tree **before** inventorying the work, so the
tree is not shaped by what happens to exist.

If the purpose is not written anywhere, derive it from the strongest evidence
available (the brief, decisions, the owner's words) and mark it as assumed.

### 2. Inventory every element bottom-up

List every element the user can meet: each page, section, sentence, image,
link, label, option, default value, error message, file. For a large work,
split the inventory by subtree and hand each part to a subagent with the
tree from step 1 (see Delegation). "Every" is literal: the inventory is the
coverage proof.

### 3. Map each element to the tree and fill the ledger

Produce the ledger, one row per element. This table is the deliverable; the
findings come from it.

| id | element (where) | function it realizes | parent function | reason it is this way | verdict |
|---|---|---|---|---|---|

- `function it realizes`: one function. If you need two, the element mixes
  functions — record MIXED.
- `reason`: why this element, in this form, at this place. "The spec says so"
  is not a reason; trace the spec line to the function it serves.
- `verdict`: OK or one of the finding codes below.

### 4. Run the checks

| Code | Check | How to find it |
|---|---|---|
| ORPHAN | Element traces to no function in the tree | Ledger row with an empty or invented parent |
| DUPLICATE | Two elements realize the same function at the same place in the user's path | Group ledger rows by function; more than one row per function in one context |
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
| Listing only problems | No proof that the rest was checked. The ledger is the proof |
| Checking elements one by one | Contradictions between siblings (COMBINED) and repeated functions (DUPLICATE) are invisible |
| Proposing additions without a parent function | The work grows with things nobody can explain later |
| Treating property reviews as the verification | Wording, design and code can all pass while an element has no reason to exist |
