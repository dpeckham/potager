# The goal

**A person says what they want, and soon they have it. They can tell whether it made things better.**

People decide what they want and what ships. Agents do the rest. The potager joins the two with as little of its own as possible.

This document says what we are trying to achieve, not how. When the way we build something and the reason for it disagree, the reason
wins.

## Why

Models are getting good at working without being told how, and the tools change all the time. Most automation of software work copies the
way teams of people do it, with their handoffs, meetings and approvals. Those exist because people are scarce and building is slow. When
building is fast, what is scarce is knowing what to want, and knowing whether you got it.

So the potager is built around agents, and it saves people's attention for the two things only they can do: wanting and judging.

## What we want to be true

**Exploring is free.** You can play with an idea, see it working and change your mind, as often as you like. Dropping an idea is a
success. Only what you decided goes further, and the rough version stays behind.

**Asking is effortless.** A sentence or one screenshot is a complete request. The potager remembers what you wanted and why, long after
the work is done.

**So is answering.** When the potager needs you, it says what there is to choose, what is good and bad about each choice, and what it would do.
A word is a complete answer.

**You judge the real thing.** What comes back is something to use, not something to read. You keep it, change it or drop it, and never have
to look at code to decide.

**Every release answers a question.** Is it better or worse than the last one, and did it do what you hoped? You see what changed and what
it did to the numbers before you release, and what customers made of it afterwards.

**You define better.** What matters is different for every product, and changes as it grows. You say what to measure, how much each thing
counts, and what better and worse mean. Adding or removing a measure is easy. The potager still measures everything it can, and may point
out something you didn't ask about.

**What gets worse gets won back.** New features often cost something: speed, size, clarity, money. The potager notices, and repairs it
without being asked.

**Nothing happens behind your back.** The potager does only what you turned on, and you can see what each part of it is for. You start with as
little as you like, and add more when you want it.

**You set the pace.** When customers get something is a business decision. How long it took to build shouldn't make it for you.

**The potager gets better too.** It is judged as strictly as the product. It looks back at its own work, and
suggests what would help most. You decide, and can have it tried on real work first.

**It runs where you work.** Mac, Linux and Windows alike. Most people will keep their code in Git and on GitHub, so those come first.

## What we believe

1. **People judge; numbers advise.** Data shows what happened and may suggest an answer. Taste and the final word belong to the person in
   charge.
2. **Measure everything.** Every change, to the product or to the potager, should show whether it helped. Nothing keeps its own score.
3. **Expect success.** Work is usually right and usually accepted, so we make that path fast and untangle the exceptions afterwards. Harm
   that can't be undone is the exception: it is stopped before customers meet it. Merging is fast and can be undone. Releasing is deliberate.
4. **Less is more.** Tell agents only what they can't know. Watch what they do, then correct it.
5. **Report, don't restrict.** The potager says what work takes in size, time and cost. It doesn't cap them.
6. **Spend only when there is a reason.** Intelligence is for problems that need it. Everything else is a script, or isn't done. Cost is
   one of the most important numbers, and it counts when deciding where things run. You can adjust whatever drives it, such as which
   agent and model does a job, and where.
7. **Everything can be replaced.** Today's best model or tool won't be next year's. No part of the potager should be hard to swap, and
   that includes its own agents. Wherever the potager uses an agent, you can choose which one. Nothing is designed around a particular
   agent or hard-coded to it, whether that is Claude, Codex or any other.
8. **Trust comes from boundaries.** Agents are free to work as they see fit because they can reach only what the work needs.

## How we will know

One number stands for the whole potager: **the time from "I want this" to "I have it".** It has three parts: time waiting on you, time
waiting on the potager, and time held back on purpose. The first two should shrink. The third is yours.

Speed alone would be easy to fake, so we also ask:

- What did it cost, and was it worth it?
- How often is the first try kept?
- Do releases get better, by the measures the person in charge cares about?
- Did customers use what was built, and did it do what was hoped?
- When the potager gives advice, does it turn out to be right?

## What it is not

- **Not a team of people played by agents.** It has no roles, meetings or approvals for their own sake.
- **Not a gate.** It never decides that something can't ship.
- **Not a replacement for taste.** It can tell you what happened. It can't tell you what to want.
- **Not a platform.** It is the least that joins the best tools together. When a tool learns to do part of its job, that part should go.
