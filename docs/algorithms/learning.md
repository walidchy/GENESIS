# Learning within a lifetime

How an organism can change its own behaviour while it lives, how that differs from what it
inherits, and what the engine does and does not claim about it.

Code: `backend/app/learning/` (`qlearning.py`, `states.py`, `controller.py`, `gridworld.py`).
Tests: `backend/tests/unit/test_qlearning.py`, `backend/tests/unit/test_learning_controller.py`.

## Two ways for behaviour to change

| | Evolution | Learning |
|---|---|---|
| Who changes | a population, across generations | one organism, within its life |
| What changes | the genomes that get copied | that organism's own estimates |
| What drives it | who survives to reproduce | the reward of each tick |
| Passed to offspring | yes, with mutation | **never** |
| Where it is stored | `Population.genes`, `Population.weights` | `Population.acquired` |

The engine keeps the two apart in storage, so an experiment can tell them apart in its
results. Nothing an organism learns is ever written into what its offspring inherit: there is
no Lamarckian inheritance in GENESIS.

## Three controllers, one representation

All three act from a table of **action values**: one number for each action in each situation
the organism can tell apart. They differ only in where the numbers come from.

| Controller | At birth | During life | Offspring receive |
|---|---|---|---|
| `qlearning` | an empty table (all zeros) | filled by Q-learning | nothing: they start empty |
| `instinct` | the parent's table, mutated | never changes | this table, mutated |
| `hybrid` | the parent's inborn table, mutated | adjusted by Q-learning | the **inborn** table, mutated |

`qlearning` is learning without evolution of behaviour, `instinct` is evolution without
learning, and `hybrid` has both. Trait genes (size, speed, sight and the rest) evolve in all
three, as in every other world.

## What an organism can tell apart

The senses are continuous; a table needs a finite number of rows. Each tick the senses are
reduced to one of **50 situations**, the product of three coarse readings:

| Reading | Values | Rule |
|---|---|---|
| food | none, ahead, left, right, in reach | bearing of the nearest pellet in sight; *ahead* is within 25° of the heading; *in reach* means the pellet touches the body |
| energy | hungry, fed | below or above half of the energy capacity |
| other | nobody, ahead, left, right, close | the nearest grazer for a hunter, the nearest hunter for a grazer; *close* is a proximity of 0.8 or more |

The index is `food + 5·energy + 10·other`.

This reduction is a modelling decision, not a fact about the world. A coarser reading learns
faster and distinguishes less; a different one would make a different learner. Whatever the
reading leaves out (temperature, terrain, the organism's own health, anything beyond the
nearest pellet) the learner cannot respond to.

## What an organism can do

Five motor commands, the same ones a neural network or a hand-written rule produces:

| Action | Turn | Throttle | Eat |
|---|---|---|---|
| forward | 0 | 1 | no |
| turn left | +1 | 0.5 | no |
| turn right | −1 | 0.5 | no |
| eat (a hunter strikes) | 0 | 0.15 | yes |
| rest | 0 | 0 | no |

None of them is a skill. Nothing tells an organism to approach food or to eat what it
touches. Whether it comes to do so is for its experience (or, for inborn tables, for
selection) to settle, and it can be measured.

## The update

Tabular Q-learning (Watkins, 1989). After a tick the organism has one transition: it was in
situation `s`, took action `a`, received reward `r` and is now in situation `s'`. It moves
its estimate towards what that transition suggests:

```
Q[s, a] ← Q[s, a] + α · (r + γ · max over a' of Q[s', a'] − Q[s, a])
```

- `α` (`learning.learning_rate`, default 0.2): how far one experience moves an estimate.
- `γ` (`learning.discount`, default 0.95): what a reward one tick later is worth now.

The update is off-policy: it bootstraps from the best next action whatever the organism does
next, so trying things at random does not bias what is learned.

**Reward.** `reward_energy · Δenergy / capacity + reward_health · Δhealth`, where the changes
are those of one tick, from before the organism moved to after it fed. It is measured before
reproduction, so giving energy to a child is never felt as a loss. The reward is chosen by
the model, not discovered by the organism: change it and the organisms learn something else.

**Exploration.** With probability `ε` the organism takes a random action instead of its
best-valued one. `ε` starts at `learning.epsilon` (0.3) at birth and is multiplied by
`learning.epsilon_decay` (0.995) every tick of the organism's life, down to
`learning.epsilon_min` (0.02), which it reaches at about 540 ticks of age. Among equally
valued best actions the choice is uniform at random, so an empty table has no built-in
favourite.

**Order within a tick.** The table is corrected at the start of the organism's next decision,
with the reward observed since the previous one, and only then is the next action chosen.
An organism that dies is removed before it could learn from its last tick: death itself is
never a reward signal, only the losses of energy and health that precede it.

Complexity: O(N·A) time per tick for N organisms and A actions; N·S·A numbers of memory
(250 per organism), and 250 more per organism for an inherited table.

## What it costs

Learning is not free. An organism that learns (`qlearning`, `hybrid`) spends
`learning.upkeep` energy every tick (default 0.004 EU; the basal rate of a size-1 organism is
0.03 EU). `instinct` pays nothing extra: it has a table but no machinery to change it. Random
tries are a second cost, paid in wasted ticks, and it is largest in the young.

Inborn tables mutate when they are inherited, by their own parameters
(`learning.innate_mutation_rate`, `learning.innate_mutation_sigma`), separate from those of
network weights. Founders start with small random values (`learning.innate_scale`), so
selection has variety to act on from the first generation.

## What is programmed and what can emerge

| Programmed | Free to emerge |
|---|---|
| the 50 situations and the 5 actions | which action is preferred in which situation |
| the update rule, `α`, `γ`, the exploration schedule | whether organisms turn towards food, eat it, avoid hunters |
| the reward (energy and health) | whether learning helps survival at all |
| the cost of learning | whether instinct, learning or both does best in a given world |

The right-hand column is what experiments are for. The engine does not assume that learning
improves survival, and a world in which it does not is a valid result.

## Validation

- **The rule itself** is checked by hand on one update, on a terminal transition, and for
  independence between learners.
- **Convergence** is checked against an established method on a problem with a known answer:
  on a small grid world, the learned table converges to the optimal values computed by value
  iteration (dynamic programming), and without exploration it demonstrably can stay wrong.
- **In the engine**: a learner born with nothing inherits nothing; an instinct never changes in
  life; offspring of a hybrid receive the inborn table, not the learned one; learned state is
  part of the state hash and of snapshots; the same seed gives the same run.

## Looking at it

Select an organism in a world of learners (`lifetime-learning`, `inherited-instinct`,
`instinct-and-learning`). The inspector shows its present situation in words, the value it
holds for each action there, the action it took and whether that was a random try, its last
reward, and a map of the action it prefers in each of the 50 situations. For a hybrid, the
table it was born with can be shown instead, and a dot marks each preference its experience
has changed. Every number comes from the engine's state; a cell is left empty when no action
stands above the others.

## Limits

- A table of action values is a running estimate of reward. Saying that an organism "prefers"
  an action means its estimate for that action is the highest, and nothing more. It does not
  understand, intend or feel anything.
- Situations are coarse, so different circumstances can look identical to the learner
  (state aliasing), and what works in one may fail in the other.
- There is no memory beyond the table: no map, no recollection of where food was. That is a
  separate mechanism.
- Estimates are noisy: the world is not stationary (others eat the same food), each learner
  has one short life, and `α` is constant, so the convergence result of the grid world does
  not carry over to the ecosystem as a guarantee.

## References

- C. J. C. H. Watkins, *Learning from Delayed Rewards*, PhD thesis, University of Cambridge, 1989.
- C. J. C. H. Watkins and P. Dayan, "Q-learning", *Machine Learning* 8, 279–292, 1992.
- R. S. Sutton and A. G. Barto, *Reinforcement Learning: An Introduction*, 2nd ed., MIT Press, 2018.
- G. E. Hinton and S. J. Nowlan, "How learning can guide evolution", *Complex Systems* 1, 495–502, 1987.
