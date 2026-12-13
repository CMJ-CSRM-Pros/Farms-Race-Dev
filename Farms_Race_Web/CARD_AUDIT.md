# V8.3 card audit

Reference: base-game rules and Glossary, https://www.rulespal.com/farms-race/rulebook (publisher overview: https://farmsracegame.com/pages/how-to-play). This is an unofficial digital adaptation, not an exact rules certification. Deluxe cards are outside scope.

## Mutations

| Card | V8.3 implementation |
|---|---|
| Adorable | Enter human territory peacefully; humans stay, defend the owner, and can absorb combat damage. The owner can peek at their own humans. Starts with a human token. Automatic ordinary damage allocation prioritizes humans. |
| Blue-Blooded | Starts with an armory and three herds; recruits normally. |
| Deranged | Any mixture of resources, total standard recipe + 1. Explicit payment selection. |
| Flying | Redistribute herds between controlled regions after preparation and before other actions; does not consume movement. Regular moves are adjacent. |
| Hyper-Intelligent | Standard recipes or four matching resources; 2:1 supply trade. |
| Insecure | Starts with plutonium; raw doubles (including double Wild and Lucky doubles) trigger a mandatory free adjacent nuke. No token. |
| Lucky | Select own production. Gains random resource on others' Wild roll; double Wild gives two of the same random type. |
| Radioactive | Immune to both kinds of nuke; may exchange Hacking for another spy if available. |
| Regenerative | Once per combat exchange, heals involved surviving herds; if already injured, choose pre-roll or post-damage. May exchange Field Hospital. No preparation heal. |
| Parasitic | Also produces from neighboring rival regions, once per qualifying region per die. |
| Zombie | Own casualties automatically retreat at 1 HP to a legal origin/neighbor where possible. No extra herds from kills and no nuke resurrection. |

## Spy cards

| Card | V8.3 implementation |
|---|---|
| Blackmail | Select an eligible higher-scoring opponent, privately reveal their resources, choose up to three. Server validates selections. |
| Double Agent | Random card-weighted theft, up to two cards per eligible opponent. Spy VP excluded from comparisons. |
| Field Hospital | Heal existing injured herds except on regions nuked that turn; offered after combat damage as an optional reaction. |
| Hacking | Optional defense before ordinary or Pocket Nuke resolves. Preserves the attacker's spent token. |
| Pocket Nuke | Adjacent target, two total damage allocated by the defending player (including allied humans), no Nuke token, allows defense and retaliation. |
| Propaganda | Pick a resource; each opponent with it gives one. |
| Thievery | Pick one resource type and receive three. |
| Capitalism VP | Reveal for one VP. |
| Carnivorous VP | Reveal for one VP. |
| Domestication VP | Reveal for one VP. |
| Plumbing VP | Reveal for one VP. |

Non-VP spies are locked on the turn they are purchased. VP cards may be revealed immediately. Mutation-authorized discard exchanges can draw from the remaining deck. There is one copy of each VP card. Non-VP multiplicities are the digital build's own distribution, totaling 24 spies overall.

## Remaining design differences

Combat is still one simultaneous exchange per attack, not the physical game's repeated roll/continue/retreat system. Normal combat uses automatic damage allocation and attacker retreat; Zombie retreat is automatic, and Regenerative timing is adapted to this shorter combat. Field Hospital is offered after the exchange has resolved (not between physical combat rounds). Flying movement and redistribution select a number of herds, healthy first. Starting mutation assignment is random instead of offering two cards; setup/map and AI policies are digital adaptations. AI declines optional nuclear retaliation. Trading between players and persistent save/load are not included. No Deluxe expansion cards. This update does not claim exact physical rules for every interaction.

## Running tests

`python -m unittest discover -s tests -v`

30 tests passed at packaging. Browser smoke test exercised actual JavaScript with two separate live HTTP sessions via a test bridge. Tests do not require Chromium; that additional smoke check was performed in development separately.
