"""Headless browser engine extracted from Farms Race V7. Desktop UI/network code omitted."""
import random
import time
from uuid import uuid4


SPECIES = [
    ("Cows", "#E53935", "COW"),
    ("Sheep", "#F5F5F5", "SHP"),
    ("Pigs", "#F48FB1", "PIG"),
    ("Chickens", "#FBC02D", "HEN"),
]

RESOURCE_TYPES = ["Wheat", "Wood", "Brick", "Weapons", "Plutonium"]

RESOURCE_COLORS = {
    "Wheat": "#F6D45B",
    "Wood": "#3F8F46",
    "Brick": "#B8623A",
    "Weapons": "#BFC7D5",
    "Plutonium": "#66D1C9",
}

RESOURCE_SYMBOLS = {
    "Wheat": "🌾",
    "Wood": "🌲",
    "Brick": "🧱",
    "Weapons": "⚔",
    "Plutonium": "☢",
}

TILE_ART_FILES = {
    "Wheat": "tile_wheat.png",
    "Wood": "tile_forest.png",
    "Brick": "tile_brick.png",
    "Weapons": "tile_weapons.png",
    "Plutonium": "tile_plutonium.png",
}

REGION_TYPES = [
    ("Fields", "Wheat"),
    ("Forest", "Wood"),
    ("Hills", "Brick"),
    ("Weapons Factory", "Weapons"),
    ("Power Plant", "Plutonium"),
]

RHOMBUS_COORDS = tuple((q, r) for r in range(-2, 3) for q in range(-2, 3))
CIRCLE_COORDS = tuple(sorted(
    {(q, r) for q in range(-2, 3) for r in range(-2, 3) if max(abs(q), abs(r), abs(q + r)) <= 2}
    | {(2, 1), (-1, 3), (-3, 2), (-2, -1), (1, -3), (3, -2)},
    key=lambda coord: (coord[1], coord[0]),
))
RECTANGLE_COORDS = tuple(sorted(
    {(q, r) for r, start, stop in ((-2, -1, 4), (-1, -2, 3), (0, -2, 3), (1, -2, 3), (2, -3, 2)) for q in range(start, stop)},
    key=lambda coord: (coord[1], coord[0]),
))
ISLAND_CORE_COORDS = tuple(sorted(
    {(q, r) for q in range(-2, 3) for r in range(-2, 3) if max(abs(q), abs(r), abs(q + r)) <= 2}
    - {(2, -2), (-2, 2)},
    key=lambda coord: (coord[1], coord[0]),
))
ISLAND_PENINSULA_COORDS = (
    ((3, 0), (4, 0)),
    ((0, 3), (0, 4)),
    ((-3, 0), (-4, 0)),
    ((0, -3), (0, -4)),
)
ISLAND_COORDS = tuple(sorted(
    set(ISLAND_CORE_COORDS).union(*(set(peninsula) for peninsula in ISLAND_PENINSULA_COORDS)),
    key=lambda coord: (coord[1], coord[0]),
))
MAP_SHAPES = (
    ("Rhombus", RHOMBUS_COORDS, ((-2, -2), (2, -2), (-2, 2), (2, 2))),
    ("Circle", CIRCLE_COORDS, ((-2, -1), (3, -2), (-3, 2), (2, 1))),
    ("Rectangle", RECTANGLE_COORDS, ((-1, -2), (3, -2), (-3, 2), (1, 2))),
    ("Island", ISLAND_COORDS, ((4, 0), (0, 4), (-4, 0), (0, -4))),
)
MAP_SHAPE_COUNT = len(MAP_SHAPES)

REGION_LABEL_COLORS = {
    "Fields": "#F3CA4E",
    "Forest": "#2E7D32",
    "Hills": "#A85F38",
    "Weapons Factory": "#9EA8B8",
    "Power Plant": "#5BC6BD",
}

BARN_COST = {"Wheat": 1, "Wood": 1, "Brick": 1, "Plutonium": 1}

ARMORY_COST = {"Weapons": 3, "Plutonium": 2}

SPY_COST = {"Wheat": 1, "Wood": 1}

NUKE_COST = {"Weapons": 1, "Plutonium": 1, "Brick": 1}

TRADE_RATE = 3

HAND_LIMIT = 7

TARGET_VP = 10

MAX_HERDS_PER_PLAYER = 12

MAX_BARNS_PER_PLAYER = 3

MAX_ARMORIES_PER_PLAYER = 2

ACTION_PHASES = {
    "prepare": {"Preparation"}, "roll_resources": {"Actions"},
    "end_turn": {"Discard"}, "move": {"Actions"}, "start_battle": {"Actions"}, "heal": {"Actions"},
    "launch_nuke": {"Actions", "Discard"}, "play_spy": {"Actions", "Discard"}, "redistribute": {"Actions"}, "blackmail_reveal": {"Actions", "Discard"},
    **{a: {"Actions", "Discard"} for a in ("build_barn", "build_armory", "buy_spy", "build_nuke", "trade")},
}

RESOURCE_DIE_FACES = ["Wheat", "Wood", "Brick", "Weapons", "Plutonium", "Wild"]

COMBAT_DIE_FACES = ["Blank", "Blank", "Hit", "Hit", "Farmer", "Miss"]

COMBAT_DIE_DAMAGE = {
    "Blank": 0,
    "Miss": 0,
    "Hit": 1,
    "Crit": 1,
    "Farmer": 0,
}

VP_CARDS = ["Capitalism VP", "Carnivorous VP", "Domestication VP", "Plumbing VP"]
# 24 cards, four unique VP cards. Exact non-VP multiplicities are a digital distribution.
SPY_DECK_TEMPLATE = ["Blackmail", "Double Agent", "Field Hospital", "Hacking", "Pocket Nuke", "Propaganda"] * 3 + ["Thievery"] * 2 + VP_CARDS
SPY_CARD_LIBRARY = {
    "Blackmail": "Reveal the resources of a higher-scoring rival, then take up to three of your choice.",
    "Double Agent": "Take up to two randomly selected resource cards from each rival with more public non-Spy VP.",
    "Field Hospital": "Heal all surviving friendly herds, except in regions struck by a nuke this turn. Can also be played after combat damage.",
    "Hacking": "React to an incoming nuke or Pocket Nuke to block its damage. Radioactive may exchange this card for a new Spy.",
    "Pocket Nuke": "Strike an adjacent region for two total damage. No Nuke token awarded. The defender allocates damage.",
    "Propaganda": "Demand one card of a selected resource from every opponent who has it.",
    "Thievery": "Receive three cards of a single chosen resource.",
    **{c: "Reveal to gain one VP, including on the turn this card was bought." for c in VP_CARDS},
}
MUTATION_CARD_LIBRARY = {
    "Adorable": "Humans join your territory peacefully and help defend it. They cannot move with your herds.",
    "Blue-Blooded": "Begin with an Armory and three healthy herds instead of a Barn and two herds.",
    "Deranged": "Build with any mix of resources, but pay one more card than the standard total.",
    "Flying": "After recruitment, freely redistribute herds among your controlled regions without using their normal action.",
    "Hyper-Intelligent": "Use normal recipes or four matching resources; supply trades cost two matching cards.",
    "Insecure": "Start with Plutonium. Whenever the raw dice match (including Lucky choices), launch a free adjacent nuke without earning a token.",
    "Lucky": "Choose your production results. On other turns, receive a random resource for each Wild rolled (two matching cards for double Wild).",
    "Radioactive": "Immune to ordinary and Pocket Nuke damage. Exchange Hacking for another Spy.",
    "Regenerative": "Heal herds in battle once, either before damage or afterward. Exchange Field Hospital for another Spy.",
    "Parasitic": "Also collect production from each adjacent rival region, counting each region only once per die.",
    "Zombie": "Your own herds that would die in combat automatically retreat at one HP when a legal retreat is available. Nukes do not trigger this.",
}
MUTATIONS = list(MUTATION_CARD_LIBRARY)

class Player:
    def __init__(self, species, color, icon, is_human=False, player_name=None, controller_id=None, is_ai_slot=False):
        self.species = species
        self.color = color
        self.icon = icon
        self.is_human = is_human
        self.player_name = player_name or ("You" if is_human else None)
        self.controller_id = controller_id
        self.is_ai_slot = is_ai_slot
        self.trading_enabled = True

        self.resources = {r: 0 for r in RESOURCE_TYPES}
        self.spy_cards = []
        self.played_spy_vp = []
        self.fresh_spies = []
        self.nuke_tokens_total = 0
        self.nuke_tokens_unspent = 0
        self.vp_tokens = 0
        self.mutation = None
        self.eliminated = False

    @property
    def display_name(self):
        if self.is_human:
            return f"You: {self.species}"
        if self.is_ai_slot:
            return f"AI {self.species}"
        if self.player_name:
            return f"{self.player_name}: {self.species}"
        return f"Remote {self.species}"

    def payment_options(self, cost):
        normal = dict(cost)
        options = [normal]
        if self.has_mutation("Hyper-Intelligent"):
            options += [{r: 4} for r in RESOURCE_TYPES]
        return [x for x in options if all(self.resources.get(r, 0) >= n for r,n in x.items())]

    def can_afford(self, cost):
        return bool(self.payment_options(cost)) or (
            self.has_mutation("Deranged") and self.total_resources() >= sum(cost.values()) + 1
        )

    def pay(self, cost, payment=None):
        if not self.can_afford(cost): return False
        if payment is None:
            if self.has_mutation("Deranged") and not self.payment_options(cost):
                payment = {}; left = sum(cost.values()) + 1
                for r in sorted(RESOURCE_TYPES, key=lambda r:self.resources[r], reverse=True):
                    n=min(left,self.resources[r]); payment[r]=n; left-=n
            else: payment=self.payment_options(cost)[0]
        if not isinstance(payment,dict) or any(r not in RESOURCE_TYPES or type(n) is not int or n<0 or n>self.resources[r] for r,n in payment.items()): return False
        payment={r:n for r,n in payment.items() if n}
        deranged_payment = self.has_mutation("Deranged") and sum(payment.values()) == sum(cost.values()) + 1
        if not deranged_payment and payment not in self.payment_options(cost): return False
        for r,n in payment.items(): self.resources[r]-=n
        return True

    def has_mutation(self, name):
        return name in self.mutation if isinstance(self.mutation, (list, tuple, set)) else self.mutation == name

    def gain(self, resource, amount=1):
        if resource in self.resources:
            self.resources[resource] += amount

    def total_resources(self):
        return sum(self.resources.values())

    def resource_text(self):
        return " | ".join(f"{r}: {self.resources[r]}" for r in RESOURCE_TYPES)

class Region:
    def __init__(self, q, r, region_type, resource):
        self.q = q
        self.r = r
        self.region_type = region_type
        self.resource = resource

        self.human_token = None       # hidden value 1-3; None after conquered/removed
        self.human_revealed = False

        # Herds are tracked as two buckets: healthy 2 HP and injured 1 HP.
        self.healthy_herds = {}
        self.injured_herds = {}

        self.barn_owner = None
        self.armory_owner = None
        self.turmoil = False
        self.attacked_this_turn = False
        self.battle_active = False
        self.battle_defender = None
        self.starting_player = None

        self.center = (0, 0)
        self.corners = []

    def total_herds(self, player_index):
        return self.healthy_herds.get(player_index, 0) + self.injured_herds.get(player_index, 0)

    def has_player_presence(self, player_index):
        return (
            self.total_herds(player_index) > 0
            or self.barn_owner == player_index
            or self.armory_owner == player_index
        )

    def controlling_player(self):
        # Rulebook-style simplification: a player controls a region if they have
        # any herd or building there. Keep the defending owner during unresolved
        # combat. A barn or armory still controls the region with zero herds.
        if self.battle_active:
            return self.battle_defender
        present = []
        for i in range(4):
            if self.has_player_presence(i):
                present.append(i)
        if len(present) == 1:
            return present[0]
        if len(present) > 1:
            # During combat, choose the player with most herds.
            return max(present, key=lambda idx: self.total_herds(idx))
        return None

    def add_herds(self, player_index, count, healthy=True):
        if healthy:
            self.healthy_herds[player_index] = self.healthy_herds.get(player_index, 0) + count
        else:
            self.injured_herds[player_index] = self.injured_herds.get(player_index, 0) + count

    def remove_herds(self, player_index, count):
        removed = 0
        # Remove injured first.
        injured = self.injured_herds.get(player_index, 0)
        take = min(count, injured)
        if take:
            self.injured_herds[player_index] = injured - take
            removed += take
        remaining = count - take
        healthy = self.healthy_herds.get(player_index, 0)
        take = min(remaining, healthy)
        if take:
            self.healthy_herds[player_index] = healthy - take
            removed += take
        self.cleanup()
        return removed

    def damage_herds(self, player_index, damage):
        """Apply damage to this player's herds. Healthy -> injured, injured -> dead."""
        casualties = 0
        for _ in range(damage):
            injured = self.injured_herds.get(player_index, 0)
            healthy = self.healthy_herds.get(player_index, 0)
            if injured > 0:
                self.injured_herds[player_index] = injured - 1
                casualties += 1
            elif healthy > 0:
                self.healthy_herds[player_index] = healthy - 1
                self.injured_herds[player_index] = self.injured_herds.get(player_index, 0) + 1
            else:
                break
        self.cleanup()
        return casualties

    def heal_herd(self, player_index):
        injured = self.injured_herds.get(player_index, 0)
        if injured <= 0:
            return False
        self.injured_herds[player_index] = injured - 1
        self.healthy_herds[player_index] = self.healthy_herds.get(player_index, 0) + 1
        self.cleanup()
        return True

    def cleanup(self):
        for d in [self.healthy_herds, self.injured_herds]:
            for k in list(d.keys()):
                if d[k] <= 0:
                    del d[k]

TURN_ORDER_MODES = ("default", "initial", "each_round")
BATTLE_WAIT_MODES = ("active", "passive")
BATTLE_RESPONSE_SECONDS = 180

class Game:
    @property
    def current_player(self):
        return self.players[self.current_player_index]


    def assign_mutations(self):
        if self.allow_duplicate_mutations:
            assignments = [random.sample(MUTATIONS, self.mutation_count) for _ in self.players]
        else:
            available = MUTATIONS[:]
            random.shuffle(available)
            assignments = [
                [available.pop() for _ in range(self.mutation_count)]
                for _ in self.players
            ]
        for player, mutations in zip(self.players, assignments):
            player.mutation = mutations[0] if self.mutation_count == 1 else mutations
        self.mutations_assigned = True

    def place_human_tokens(self):
        # Starting regions do not receive human tokens.
        for region in self.regions:
            if (region.q, region.r) in self.starting_coords():
                region.human_token = None
            else:
                # Rulebook distribution: more 2s than 1s/3s.
                region.human_token = random.choice([1, 2, 2, 2, 2, 3, 3])
                region.human_revealed = False

    def starting_coords(self):
        return list(self.map_starting_coordinates)

    def place_starting_building_and_herds(self, player_index, region):
        region.starting_player = player_index
        region.barn_owner = player_index
        region.add_herds(player_index, 2, healthy=True)
        region.human_token = None
        region.human_revealed = False
        if self.players[player_index].has_mutation("Adorable"): region.human_token=random.choice([1,2,2,3])
        if self.players[player_index].has_mutation("Insecure"): self.players[player_index].gain("Plutonium")

        # Blue-Blooded mutation gets armory instead of barn and extra herd.
        if self.players[player_index].has_mutation("Blue-Blooded"):
            region.barn_owner = None
            region.armory_owner = player_index
            region.add_herds(player_index, 1, healthy=True)

    def neighbors(self, region):
        dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]
        result = []
        for dq, dr in dirs:
            n = self.region_lookup.get((region.q + dq, region.r + dr))
            if n:
                result.append(n)
        return result

    def hex_distance(self, a, b):
        dq = a.q - b.q
        dr = a.r - b.r
        return max(abs(dq), abs(dr), abs(dq + dr))

    def movement_range_for_player(self, player_index):
        return 1

    def movement_targets(self, source_region, player_index):
        max_range = self.movement_range_for_player(player_index)
        return [
            region for region in self.regions
            if region is not source_region and self.hex_distance(source_region, region) <= max_range
        ]

    def add_log(self, text):
        self.turn_log.append(text)
        self.turn_log = self.turn_log[-50:]

    def controlled_by(self, player_index):
        return [r for r in self.regions if r.controlling_player() == player_index]

    def total_herds(self, player_index):
        return sum(r.total_herds(player_index) for r in self.regions)

    def building_count(self, player_index):
        return sum(1 for r in self.regions if r.barn_owner == player_index or r.armory_owner == player_index)

    def barn_count(self, player_index):
        return sum(1 for r in self.regions if r.barn_owner == player_index)

    def armory_count(self, player_index):
        return sum(1 for r in self.regions if r.armory_owner == player_index)

    def visible_vp(self, player_index):
        player = self.players[player_index]
        barns = self.barn_count(player_index)
        armories = self.armory_count(player_index) * 2
        nukiest = 1 if self.nukiest_owner == player_index else 0
        spy_vp = len(player.played_spy_vp)
        return barns + armories + player.vp_tokens + nukiest + spy_vp

    def perform_preparation(self, idx):
        for region in self.regions:
            for building_owner in (region.barn_owner,region.armory_owner):
                if building_owner==idx:
                    self.add_herds_with_supply_cap(idx,region,1,healthy=True)

        self.flying_open = self.players[idx].has_mutation("Flying")
        self.reset_ready(idx)

    def mark_conquest(self, region):
        already_pending=region.turmoil
        region.turmoil=True
        return ('Turmoil already present' if already_pending else 'Turmoil placed')+'; 1 VP awaits the controller at the start of their turn.'

    def reset_ready(self, idx):
        self.ready={r:[r.healthy_herds.get(idx,0),r.injured_herds.get(idx,0)] for r in self.regions}

    def redistrib(self, idx, source, target, count):
        if not self.flying_open or not self.players[idx].has_mutation('Flying') or source is target or source.controlling_player()!=idx or target.controlling_player()!=idx or type(count) is not int or not 1<=count<=source.total_herds(idx): return False
        h=min(count,source.healthy_herds.get(idx,0)); n=count-h
        source.healthy_herds[idx]=source.healthy_herds.get(idx,0)-h; source.injured_herds[idx]=source.injured_herds.get(idx,0)-n; source.cleanup()
        target.add_herds(idx,h); target.add_herds(idx,n,False); target.cleanup(); self.reset_ready(idx); return True

    def damage_in_combat(self, idx, region, damage, retreat, lines):
        losses=region.damage_herds(idx,damage)
        if losses and self.players[idx].has_mutation('Zombie') and retreat is not None:
            retreat.add_herds(idx,losses,False)
            lines.append(f'{self.players[idx].species}: {losses} dying herds escaped as injured survivors (Zombie).')
        return losses

    def regenerate(self, idx, region, lines):
        if self.players[idx].has_mutation('Regenerative'):
            n=region.injured_herds.get(idx,0)
            while region.heal_herd(idx): pass
            if n: lines.append(f'{self.players[idx].species}: Regenerative healed {n} surviving herds.')

    def combat_hospital(self, idx):
        if self.battle_context is None and self.spy_ready(idx,'Field Hospital') and any(r.injured_herds.get(idx,0) and r not in self.nuked_regions for r in self.regions):
            self.events.append({'kind':'hospital','idx':idx})


    def add_herds_with_supply_cap(self, player_index, region, count, healthy=True):
        available = max(0, MAX_HERDS_PER_PLAYER - self.total_herds(player_index))
        amount = min(count, available)
        if amount > 0:
            region.add_herds(player_index, amount, healthy=healthy)
        return amount

    def ready_herds(self, source, idx):
        h,n=self.ready.get(source,[0,0])
        return min(h,source.healthy_herds.get(idx,0)),min(n,source.injured_herds.get(idx,0))

    def move_or_attack(self, idx, source, target, count, human_initiated=False):
        if target not in self.movement_targets(source,idx) or type(count) is not int: return False
        h,n=self.ready_herds(source,idx)
        if not 1<=count<=h+n: return False
        moving_h=min(count,h); moving_n=count-moving_h
        self.ready[source]=[h-moving_h,n-moving_n]
        source.healthy_herds[idx]=source.healthy_herds.get(idx,0)-moving_h; source.injured_herds[idx]=source.injured_herds.get(idx,0)-moving_n; source.cleanup()
        owner=target.controlling_player(); enemy=owner is not None and owner!=idx
        target.add_herds(idx,moving_h); target.add_herds(idx,moving_n,False); target.cleanup()
        undefended_enemy=enemy and target.total_herds(owner)==0 and target.human_token is None
        if undefended_enemy:
            if target.barn_owner==owner: target.barn_owner=None
            if target.armory_owner==owner: target.armory_owner=None
            reward=self.mark_conquest(target); target.attacked_this_turn=True
            self.turn_attacked_regions.add(target)
            self.last_roll_text=f'{self.players[idx].species} conquered an undefended property. {reward}'
            self.add_log(self.last_roll_text)
        elif enemy or (owner is None and target.human_token and not self.players[idx].has_mutation('Adorable')):
            self.resolve_combat(idx,target,owner,source,[(source,moving_h,moving_n)]); self.turn_attacked_regions.add(target); target.attacked_this_turn=True
        elif target.human_token and owner is None:
            self.last_roll_text='Adorable: humans welcomed the herds without a fight.'; self.add_log(self.last_roll_text)
        else: self.last_roll_text=f'{self.players[idx].species} moved {count} herd(s).'
        # Conquest after a nuke can occur without a combat.
        if target.controlling_player()==idx and not enemy and self.turn_start_owners.get(target) not in (None,idx):
            reward=self.mark_conquest(target)
            self.last_roll_text=f'{self.players[idx].species} conquered a region cleared by Nukes. {reward}'
            self.add_log(self.last_roll_text)
        return True

    def begin_battle(self, a, region, d, origin, source_allocations=None):
        origins=source_allocations or ([(origin,0,0)] if origin is not None else [])
        self.battle_context=dict(attacker=a, region=region, defender=d, original_defender=d, origin=origin, origins=origins, round=0, regen_used=set(), exchanges=[], stage='resolving', ready={}, retreats={}, deadline=None)
        region.battle_active=True; region.battle_defender=d
        self.battle_context['properties_before']=self.battle_property_snapshots(self.battle_context)

    def battle_property_snapshots(self, context):
        target=context['region']; participants=(context['attacker'],context.get('original_defender'))
        regions=[target]+[source for source,_,_ in context['origins']]+[r for r in self.neighbors(target) if r.controlling_player() in participants and r.controlling_player() is not None]; seen=set(); snapshots=[]
        for region in regions:
            coordinate=(region.q,region.r)
            if coordinate in seen: continue
            seen.add(coordinate)
            snapshots.append(dict(id=f'{region.q},{region.r}',q=region.q,r=region.r,target=region is target,
                terrain=region.region_type,resource=region.resource,owner=region.controlling_player(),
                healthy=region.healthy_herds.copy(),injured=region.injured_herds.copy(),
                humans=(region.human_token if region is target or region.human_revealed else '?') if region.human_token is not None else None,
                barn=region.barn_owner,armory=region.armory_owner,turmoil=region.turmoil))
        return snapshots

    def resolve_combat(self, attacker_idx, region, defender_idx, origin_region=None, source_allocations=None):
        a=attacker_idx; d=defender_idx if defender_idx!=a else None
        self.begin_battle(a,region,d,origin_region,source_allocations)
        for i in (a,d):
            if i is not None and self.players[i].has_mutation('Regenerative') and region.injured_herds.get(i,0)>0:
                if self.players[i].is_ai_slot:
                    self.regenerate(i,region,[])
                    return self.combat_exchange(a,region,d,origin_region,regen_used=i)
                self.events.append(dict(kind='regen',idx=i,region=region,attacker=a,defender=d,origin=origin_region))
                self.status='Regenerative: choose healing timing.'; return
        return self.combat_exchange(a,region,d,origin_region)

    def battle_record(self, **result):
        if self.battle_context is not None:
            result['properties_before']=self.battle_context['properties_before']
            result['properties_after']=self.battle_property_snapshots(self.battle_context)
            result['original_defender']=self.battle_context.get('original_defender')
            result['exchanges']=[{key:value for key,value in exchange.items() if key!='exchanges'} for exchange in self.battle_context['exchanges']]
        self.battle_serial+=1
        self.last_battle=dict(id=self.battle_serial, **result)
        for idx in (result['attacker'],result['defender'],self.battle_context.get('original_defender') if self.battle_context else None):
            if idx is not None: self.battle_reports[idx]=self.last_battle

    def finish_battle(self, region):
        region.battle_active=False; region.battle_defender=None
        if self.battle_context is not None:
            self.battle_context['stage']='summary'
            self.battle_context['ready']={}
            self.battle_context['deadline']=None
            self.status='Battle concluded. Review the report.'

    def damage_allocations(self, idx, region, damage, humans=0):
        healthy=region.healthy_herds.get(idx,0); injured=region.injured_herds.get(idx,0)
        amount=min(damage,healthy*2+injured+humans)
        choices=[]
        for killed_healthy in range(healthy+1):
            for wounded in range(healthy-killed_healthy+1):
                for killed_injured in range(injured+1):
                    for killed_humans in range(humans+1):
                        result=(healthy-killed_healthy-wounded,injured-killed_injured+wounded,humans-killed_humans)
                        if 2*killed_healthy+wounded+killed_injured+killed_humans==amount:
                            choices.append(dict(killed_healthy=killed_healthy,wounded=wounded,killed_injured=killed_injured,killed_humans=killed_humans,healthy_after=result[0],injured_after=result[1]))
        return choices

    def apply_combat_damage(self, idx, region, damage, retreat, allocation=None):
        before_healthy=region.healthy_herds.get(idx,0); before_injured=region.injured_herds.get(idx,0)
        if allocation is None:
            healthy=before_healthy; injured=before_injured; wounded=0; killed_healthy=0; injured_killed=0
            for _ in range(damage):
                if injured:
                    injured-=1
                    if wounded:
                        wounded-=1; killed_healthy+=1
                    else: injured_killed+=1
                elif healthy:
                    healthy-=1; injured+=1; wounded+=1
                else: break
            region.healthy_herds[idx]=healthy; region.injured_herds[idx]=injured; region.cleanup()
        else:
            killed_healthy=allocation['killed_healthy']; wounded=allocation['wounded']; injured_killed=allocation['killed_injured']
            region.healthy_herds[idx]=before_healthy-killed_healthy-wounded
            region.injured_herds[idx]=before_injured-injured_killed+wounded
            region.cleanup()
        casualties=killed_healthy+injured_killed
        escaped=casualties if casualties and self.players[idx].has_mutation('Zombie') and retreat is not None else 0
        if escaped:
            retreat.add_herds(idx,escaped,False)
        return dict(wounded=wounded,killed_healthy=killed_healthy,killed_injured=injured_killed,escaped=escaped)

    def combat_exchange(self, a, region, d, origin_region=None, regen_used=None):
        if self.battle_context is None:
            self.begin_battle(a,region,d,origin_region)
        ctx=self.battle_context; ctx['round']+=1
        ctx['stage']='resolving'
        ctx['ready']={}
        ctx['deadline']=None
        used=ctx['regen_used']
        if regen_used is not None: used.add(regen_used)
        humans=region.human_token or 0; humans_before=humans
        lines=[f'Combat in {region.region_type} · exchange {ctx["round"]}']; region.human_revealed=bool(humans)
        def units(i):
            return dict(healthy=region.healthy_herds.get(i,0),injured=region.injured_herds.get(i,0)) if i is not None else dict(healthy=0,injured=0)
        before_a,before_d=units(a),units(d)
        ar,ad=self.roll_combat_dice(region.total_herds(a)); dr,dd=self.roll_combat_dice((region.total_herds(d) if d is not None else 0)+humans)
        ab=self.armory_count(a); db=self.armory_count(d) if d is not None else 0
        ad+=ab; dd+=db; attack_damage=ad
        lines += [f'Attacker {ar}: {ad} damage; defense {dr}: {dd} damage.']
        if humans:
            farmer_hits=sum(x=='Farmer' for x in ar)
            human_hits=min(humans,farmer_hits+(ad if d is None else 0)); humans-=human_hits
            if d is None: ad=0
            region.human_token=humans or None; region.human_revealed=bool(humans)
        retreat=origin_region or next((source for source,_,_ in ctx['origins']),None) or self.find_retreat_region(region,a)
        dretreat=self.find_retreat_region(region,d) if d is not None else None
        ctx['pending_exchange']=dict(
            attacker=a,defender=d,region=region,origin=origin_region,retreat=retreat,defender_retreat=dretreat,
            before_attacker=before_a,before_defender=before_d,attacker_rolls=ar,defender_rolls=dr,
            attack_damage=attack_damage,defense_damage=dd,attacker_bonus=ab,defender_bonus=db,
            humans_before=humans_before,humans_after=humans,human_killed=humans_before-humans,farmer_hits=min(humans_before,sum(x=='Farmer' for x in ar)),
            notes=lines[2:],damage_queue=[(a,dd,retreat)]+([(d,ad,dretreat)] if d is not None else []),
            damage_results={})
        self.continue_combat_damage()

    def continue_combat_damage(self):
        ctx=self.battle_context; pending=ctx['pending_exchange']; region=pending['region']
        while pending['damage_queue']:
            idx,damage,retreat=pending['damage_queue'][0]
            humans=(region.human_token or 0) if idx==pending['defender'] else 0
            choices=self.damage_allocations(idx,region,damage,humans)
            if damage>0 and choices and not self.players[idx].is_ai_slot:
                options=[]
                for i,choice in enumerate(choices):
                    options.append(dict(choice,value=str(i),label=f"{choice['wounded']} healthy injured · {choice['killed_healthy']} healthy killed · {choice['killed_injured']} injured killed · {choice['killed_humans']} humans killed"))
                ctx['stage']='damage'
                ctx['deadline']=time.monotonic()+BATTLE_RESPONSE_SECONDS if self.battle_wait_mode=='active' else None
                self.events.append(dict(kind='battle_damage',idx=idx,region=region,damage=min(damage,region.healthy_herds.get(idx,0)*2+region.injured_herds.get(idx,0)+humans),options=options))
                self.status=f'{self.players[idx].species}: choose how to assign battle damage.'
                return
            allocation=choices[0] if choices and humans else None
            if allocation and allocation['killed_humans']:
                region.human_token=humans-allocation['killed_humans'] or None
            result=self.apply_combat_damage(idx,region,damage,retreat,allocation)
            pending['damage_results'][idx]=result
            pending['damage_queue'].pop(0)
        self.finish_combat_exchange()

    def finish_combat_exchange(self):
        ctx=self.battle_context; pending=ctx['pending_exchange']; region=pending['region']
        a=pending['attacker']; d=pending['defender']; humans=region.human_token or 0; lines=pending['notes']
        aloss=sum(pending['damage_results'].get(a,{}).get(k,0) for k in ('killed_healthy','killed_injured'))
        dloss=sum(pending['damage_results'].get(d,{}).get(k,0) for k in ('killed_healthy','killed_injured')) if d is not None else 0
        retreat=pending['retreat']; dretreat=pending['defender_retreat']
        for i in (a,d):
            if i is not None and i not in ctx['regen_used'] and self.players[i].has_mutation('Regenerative') and region.injured_herds.get(i,0):
                self.regenerate(i,region,lines); ctx['regen_used'].add(i)
        after_a=dict(healthy=region.healthy_herds.get(a,0),injured=region.injured_herds.get(a,0))
        after_d=dict(healthy=region.healthy_herds.get(d,0),injured=region.injured_herds.get(d,0)) if d is not None else dict(healthy=0,injured=0)
        alive=region.total_herds(a)>0; defended=bool(humans or (d is not None and region.total_herds(d)))
        if alive and not defended:
            lines.append('Attacker takes control.')
            conquered=ctx.get('original_defender')
            if conquered is not None:
                if region.barn_owner==conquered: region.barn_owner=None
                if region.armory_owner==conquered: region.armory_owner=None
                lines.append('Conquest: '+self.mark_conquest(region))
            else:
                lines.append('No conquest VP or Turmoil marker for taking a region from humans.')
            outcome='victory'; self.finish_battle(region)
        elif alive:
            outcome='decision'; lines.append('Both sides remain. Attacker and defender must ready for the next exchange.')
            ctx['stage']='round'
            ctx['deadline']=time.monotonic()+BATTLE_RESPONSE_SECONDS if self.battle_wait_mode=='active' else None
        else:
            outcome='defeat'; lines.append('No attacking herds remain in the region.'); self.finish_battle(region)
        attack_damage=pending['attack_damage']; defense_damage=pending['defense_damage']
        attacker_damage=pending['damage_results'].get(a,{})
        defender_damage=pending['damage_results'].get(d,{}) if d is not None else {}
        self.battle_record(round=ctx['round'], attacker=a, defender=d, region=f'{region.q},{region.r}', terrain=region.region_type,
            origin=f'{pending["origin"].q},{pending["origin"].r}' if pending['origin'] else None, outcome=outcome, can_retreat=retreat is not None,
            attacker_rolls=pending['attacker_rolls'], defender_rolls=pending['defender_rolls'],
            attack_damage=attack_damage, defense_damage=defense_damage, attacker_bonus=pending['attacker_bonus'], defender_bonus=pending['defender_bonus'],
            farmer_hits=pending['farmer_hits'],
            attacker_before=pending['before_attacker'], defender_before=pending['before_defender'], attacker_after=after_a, defender_after=after_d,
            humans_before=pending['humans_before'], humans_after=humans, humans_killed=pending['humans_before']-humans,
            attacker_losses=aloss, defender_losses=dloss, attacker_damage=attacker_damage, defender_damage=defender_damage,
            attacker_escaped=attacker_damage.get('escaped',0), defender_escaped=defender_damage.get('escaped',0),
            attacker_origins=[dict(region=f'{src.q},{src.r}',healthy=h,injured=n) for src,h,n in ctx['origins']], notes=lines)
        ctx['exchanges'].append(self.last_battle.copy())
        self.last_roll_text='\n'.join(lines); self.add_log(lines[-1]); self.status=lines[-1]
        ctx.pop('pending_exchange',None)
        if outcome=='decision':
            self.status='Both sides remain. Choose legal responses and ready for the next exchange.'
        else:
            for i in (d,a):
                if i is not None and self.spy_ready(i,'Field Hospital') and self.can_play_battle_hospital(i):
                    self.status='Battle concluded. Review the report or use an eligible Field Hospital.'

    def battle_decision(self, e, choice):
        if choice not in ('continue','retreat'): raise ValueError('Choose continue or retreat.')
        return self.battle_action(e['idx'], 'battle_ready', {'choice':choice})

    def can_play_battle_hospital(self, idx):
        return self.spy_ready(idx,'Field Hospital') and any(
            r.injured_herds.get(idx,0) and r not in self.nuked_regions for r in self.regions
        )

    def battle_retreat_targets(self, context, idx):
        return [r for r in self.neighbors(context['region']) if r.controlling_player()==idx]

    def battle_retreat_allocation(self, context, idx, allocations):
        region=context['region']; targets=self.battle_retreat_targets(context,idx)
        healthy=region.healthy_herds.get(idx,0); injured=region.injured_herds.get(idx,0)
        if not targets or not healthy+injured: raise ValueError('No legal retreat region.')
        if allocations is None and len(targets)==1:
            allocations=[dict(region=f'{targets[0].q},{targets[0].r}',healthy=healthy,injured=injured)]
        if not isinstance(allocations,list) or not allocations: raise ValueError('Allocate all surviving herds to adjacent properties.')
        result=[]; seen=set()
        for item in allocations:
            if not isinstance(item,dict): raise ValueError('Invalid retreat allocation.')
            target=self.region(item.get('region')); h=item.get('healthy'); n=item.get('injured')
            if target not in targets or target in seen or type(h) is not int or type(n) is not int or h<0 or n<0 or not h+n:
                raise ValueError('Invalid retreat allocation.')
            seen.add(target); result.append((target,h,n))
        if sum(h for _,h,_ in result)!=healthy or sum(n for _,_,n in result)!=injured:
            raise ValueError('Allocate all surviving healthy and injured herds.')
        return result

    def retreat_battle_herds(self, context, idx, allocations):
        region=context['region']
        region.healthy_herds[idx]=0; region.injured_herds[idx]=0; region.cleanup()
        for target,healthy,injured in allocations:
            target.add_herds(idx,healthy,True); target.add_herds(idx,injured,False)

    def finish_battle_round(self):
        context=self.battle_context
        attacker=context['attacker']; defender=context['defender']
        choice=context['ready'][attacker]
        defender_choice=context['ready'].get(defender)
        if choice=='retreat' or defender_choice=='retreat':
            idx=attacker if choice=='retreat' else defender
            allocations=context['retreats'][idx]
            self.retreat_battle_herds(context,idx,allocations)
            self.add_log(f'{self.players[idx].species} retreated from {context["region"].q},{context["region"].r}.')
            self.last_roll_text=self.turn_log[-1]
            if idx==defender and context['region'].human_token:
                context['defender']=None; context['ready']={}; context['retreats']={}; context['deadline']=None
                self.combat_exchange(attacker,context['region'],None,context['origin'])
                return
            result=dict(self.last_battle); result.pop('id',None)
            if idx==defender:
                region=context['region']
                if region.barn_owner==defender: region.barn_owner=None
                if region.armory_owner==defender: region.armory_owner=None
                note='Defender retreated. '+self.mark_conquest(region)
                outcome='victory'
            else:
                note='Attacker retreated to adjacent properties.'; outcome='retreated'
            self.finish_battle(context['region'])
            result.update(outcome=outcome,retreat_to=', '.join(f'{r.q},{r.r}' for r,_,_ in allocations),
                         notes=result['notes'][:-1]+[note])
            self.battle_record(**result)
            context['exchanges'][-1]=self.last_battle.copy()
            return
        context['ready']={}; context['retreats']={}
        context['deadline']=None
        self.combat_exchange(attacker,context['region'],defender,context['origin'])

    def battle_action(self, idx, action, data):
        context=self.battle_context
        if context is None or idx not in (context['attacker'],context['defender']):
            raise ValueError('You are not a participant in this battle.')
        if action=='battle_close':
            if context['stage']!='summary': raise ValueError('The battle is not ready to close.')
            self.battle_context=None
            self.status='Battle report closed. Continue the turn.'
            return
        if action=='battle_hospital':
            if context['stage'] not in ('round','summary') or not self.can_play_battle_hospital(idx):
                raise ValueError('Field Hospital is not available.')
            self.consume_spy(idx,'Field Hospital')
            self.heal_hospital(idx)
            self.add_log(f'{self.players[idx].species} played Field Hospital.')
            if context['stage']=='round' and self.battle_wait_mode=='active':
                context['deadline']=time.monotonic()+BATTLE_RESPONSE_SECONDS
            return
        if action!='battle_ready' or context['stage']!='round':
            raise ValueError('No battle response is pending.')
        if idx in context['ready']:
            raise ValueError('You have already readied for this exchange.')
        choice=data.get('choice')
        if choice=='ready' and idx==context['defender']: choice='continue'
        if choice not in ('continue','retreat'): raise ValueError('Choose continue or retreat.')
        if choice=='retreat':
            context['retreats'][idx]=self.battle_retreat_allocation(context,idx,data.get('allocations'))
        context['ready'][idx]=choice
        participants=[context['attacker']]+([context['defender']] if context['defender'] is not None else [])
        if all(i in context['ready'] for i in participants):
            self.finish_battle_round()
        else:
            waiting=[self.players[i].species for i in participants if i not in context['ready']]
            if self.battle_wait_mode=='active':
                context['deadline']=time.monotonic()+BATTLE_RESPONSE_SECONDS
            self.status='Waiting for '+', '.join(waiting)+' to ready for the next exchange.'

    def battle_timeout_due(self):
        context=self.battle_context
        return bool(context and context['stage'] in ('round','damage') and self.battle_wait_mode=='active' and
                    context['deadline'] is not None and time.monotonic()>=context['deadline'])

    def battle_ai_pending(self):
        context=self.battle_context
        if context is None: return False
        if self.events and self.events[-1]['kind']=='battle_damage' and self.players[self.events[-1]['idx']].is_ai_slot:
            return True
        if context['stage']=='summary':
            return all(self.players[i].is_ai_slot for i in (context['attacker'],context['defender']) if i is not None)
        return context['stage']=='round' and any(
            self.players[i].is_ai_slot and i not in context['ready']
            for i in (context['attacker'],context['defender']) if i is not None
        )

    def roll_combat_dice(self, dice_count):
        rolls = [random.choice(COMBAT_DIE_FACES) for _ in range(max(0, dice_count))]
        damage = sum(COMBAT_DIE_DAMAGE[result] for result in rolls)
        return rolls, damage

    def roll_damage(self, dice_count):
        # Kept for compatibility with older AI/helper code.
        _, damage = self.roll_combat_dice(dice_count)
        return damage

    def retreat_attackers(self, combat_region, attacker_idx, origin_region=None):
        h = combat_region.healthy_herds.get(attacker_idx, 0)
        inj = combat_region.injured_herds.get(attacker_idx, 0)
        if h <= 0 and inj <= 0:
            return False

        retreat = origin_region if origin_region is not None else self.find_retreat_region(combat_region, attacker_idx)
        if retreat is None:
            return False

        combat_region.healthy_herds[attacker_idx] = 0
        combat_region.injured_herds[attacker_idx] = 0
        combat_region.cleanup()
        retreat.add_herds(attacker_idx, h, True)
        retreat.add_herds(attacker_idx, inj, False)
        return True

    def find_retreat_region(self, from_region, player_idx):
        controlled = [n for n in self.neighbors(from_region) if n.controlling_player() == player_idx]
        if controlled:
            return random.choice(controlled)
        empty = [n for n in self.neighbors(from_region) if n.controlling_player() is None and (n.human_token is None or self.players[player_idx].has_mutation("Adorable"))]
        if empty:
            return random.choice(empty)
        return None

    def nuke_targets(self, idx, origin=None):
        return [r for r in self.regions if any(n.controlling_player()==idx or n is origin for n in self.neighbors(r))]

    def spy_ready(self,idx,card):
        p=self.players[idx]
        return p.spy_cards.count(card) > (0 if card in VP_CARDS else p.fresh_spies.count(card))

    def consume_spy(self,idx,card):
        p=self.players[idx]; p.spy_cards.remove(card)
        if card in p.fresh_spies and p.spy_cards.count(card)<p.fresh_spies.count(card): p.fresh_spies.remove(card)

    def buy_spy(self,idx,payment=None):
        p=self.players[idx]
        if not self.spy_deck or not p.pay(SPY_COST,payment): return False
        c=self.spy_deck.pop(); p.spy_cards.append(c); p.fresh_spies.append(c); return True

    def nuke_supply(self): return max(0,16-sum(p.nuke_tokens_total for p in self.players))

    def can_retaliate(self,idx,origin):
        p=self.players[idx]
        return bool(self.nuke_targets(idx,origin)) and (p.nuke_tokens_unspent>0 or (self.nuke_supply()>0 and p.can_afford(NUKE_COST)) or self.spy_ready(idx,'Pocket Nuke'))

    def strike(self,region,attacker,pocket=False,allow_response=True):
        victim=region.controlling_player()
        if victim is not None and victim!=attacker and (self.spy_ready(victim,'Hacking') or (pocket and (region.total_herds(victim)>0 or region.human_token) and not self.players[victim].has_mutation('Radioactive'))):
            self.events.append(dict(kind='strike',idx=victim,attacker=attacker,region=region,pocket=pocket)); self.status='Waiting for nuclear defense.'
        else:
            self.finish_strike(region,attacker,pocket,victim,False,None,allow_response)

    def finish_strike(self,r,attacker,pocket,victim,blocked=False,allocation=None,allow_response=True):
        def property_state(viewer):
            owner=r.controlling_player()
            humans=(r.human_token if r.human_revealed or (owner==viewer and self.players[viewer].has_mutation('Adorable')) else '?') if r.human_token is not None else None
            return dict(healthy=r.healthy_herds.copy(),injured=r.injured_herds.copy(),humans=humans)
        recipients={i:property_state(i) for i in {attacker,victim} if i is not None and not self.players[i].is_ai_slot}
        if not blocked:
            self.nuked_regions.add(r)
            human_damage=2 if pocket else (r.human_token or 0)
            turn_idx=self.current_player_index
            old_h=r.healthy_herds.get(turn_idx,0); old_n=r.injured_herds.get(turn_idx,0)
            for i,p in enumerate(self.players):
                if p.has_mutation('Radioactive'): continue
                if pocket:
                    if allocation is not None and i==victim:
                        ik,hk,hi,hd=allocation; human_damage=hd
                        r.injured_herds[i]=r.injured_herds.get(i,0)-ik+hi; r.healthy_herds[i]=r.healthy_herds.get(i,0)-hk-hi
                    else:
                        # Spend only two damage total, including any allied humans.
                        if i==victim:
                            human_damage=min(2,r.human_token or 0); r.damage_herds(i,2-human_damage)
                        elif r.total_herds(i): r.damage_herds(i,2)
                else:
                    h=r.healthy_herds.pop(i,0); r.injured_herds.pop(i,None)
                    if h: r.injured_herds[i]=h
                r.cleanup()
            if r.human_token and not (victim is not None and self.players[victim].has_mutation('Radioactive')):
                r.human_token=max(0,r.human_token-human_damage) or None; r.human_revealed=bool(r.human_token)
            if r in self.ready:
                i=self.current_player_index; h,n=self.ready[r]
                new_h=r.healthy_herds.get(i,0); new_n=r.injured_herds.get(i,0)
                if not pocket and not self.players[i].has_mutation('Radioactive'): self.ready[r]=[0,min(h,new_n)]
                elif pocket and not self.players[i].has_mutation('Radioactive'):
                    if allocation is not None and i==victim: ik,hk,hi,_=allocation
                    else:
                        # Default applies damage to injured herds first, then healthy.
                        damage=2-(human_damage if i==victim else 0)
                        ik=min(old_n,damage); remain=damage-ik; hk=min(old_h,remain//2); hi=min(max(0,old_h-hk),remain%2)
                    # Prefer to preserve ready pieces when otherwise identical.
                    lost_h=max(0,h-new_h); self.ready[r]=[min(h,new_h),min(new_n,max(0,n-ik)+min(lost_h,hi))]
                else: self.ready[r]=[min(h,new_h),min(n,new_n)]
        label='Pocket Nuke' if pocket else 'Nuke'
        self.last_roll_text=f'{label} at {r.region_type}: '+('blocked by Hacking.' if blocked else 'resolved; Radioactive herds immune.')
        self.add_log(self.last_roll_text)
        self.nuke_report_serial+=1
        for i,before in recipients.items():
            self.nuke_reports[i].append(dict(id=self.nuke_report_serial,attacker=attacker,victim=victim,pocket=pocket,blocked=blocked,
                region=f'{r.q},{r.r}',terrain=r.region_type,resource=r.resource,before=before,after=property_state(i)))
        if allow_response and victim is not None and victim!=attacker and self.can_retaliate(victim,r): self.events.append(dict(kind='retaliate',idx=victim,region=r,attacker=attacker))

    def apply_nuke_damage(self, region, attacker_index):
        self.strike(region,attacker_index)

    def heal_hospital(self,idx):
        for r in self.regions:
            if r not in self.nuked_regions:
                while r.heal_herd(idx): pass
        # A free spy heal does not restore already-used normal actions.
        if idx==self.current_player_index:
            for r,(h,n) in self.ready.items():
                if r not in self.nuked_regions: self.ready[r]=[min(h+n,r.healthy_herds.get(idx,0)),0]

    def event_options(self,e):
        if e['kind'] in ('insecure','retaliate'): return self.nuke_targets(e['idx'], e.get('region'))
        return []

    def resolve_event(self,idx,data):
        e=self.events[-1]; p=self.players[idx]; kind=e['kind']; choice=data.get('choice')
        if idx!=e['idx']: raise ValueError('Another player must respond.')
        if kind=='regen':
            if choice not in ('before','after'): raise ValueError('Choose healing timing.')
            self.events.pop()
            if choice=='before': self.regenerate(idx,e['region'],[])
            self.combat_exchange(e['attacker'],e['region'],e['defender'],e['origin'],idx if choice=='before' else None)
        elif kind=='battle':
            self.battle_decision(e,choice)
        elif kind=='hospital':
            if choice not in ('play','pass'): raise ValueError('Choose play or pass.')
            if choice=='play':
                if not self.spy_ready(idx,'Field Hospital'): raise ValueError('Card unavailable.')
                self.consume_spy(idx,'Field Hospital'); self.heal_hospital(idx); self.add_log(f'{p.species} played Field Hospital.')
            self.events.pop()
        elif kind=='strike':
            r=e['region']; pocket=e['pocket']; allocation=None
            if choice=='hack':
                if not self.spy_ready(idx,'Hacking'): raise ValueError('Hacking unavailable.')
                self.consume_spy(idx,'Hacking')
            elif choice=='accept':
                if pocket and not p.has_mutation('Radioactive'):
                    h=r.healthy_herds.get(idx,0); n=r.injured_herds.get(idx,0); a=data.get('allocation')
                    if a is not None:
                        if not isinstance(a,list) or len(a)!=4 or any(type(x) is not int or x<0 for x in a): raise ValueError('Invalid damage allocation.')
                        ik,hk,hi,hd=a
                        if ik>n or hk+hi>h or hd>(r.human_token or 0) or ik+2*hk+hi+hd!=min(2,h*2+n+(r.human_token or 0)): raise ValueError('Assign all damage to existing herds.')
                        allocation=a
            else: raise ValueError('Choose Hacking or accept damage.')
            self.events.pop(); self.finish_strike(r,e['attacker'],pocket,idx,choice=='hack',allocation)
        elif kind=='battle_damage':
            options=e.get('options',[])
            choice=data.get('allocation')
            if not isinstance(choice,str) or not choice.isdigit() or int(choice)>=len(options):
                raise ValueError('Choose a listed damage allocation.')
            pending=self.battle_context.get('pending_exchange') if self.battle_context else None
            if not pending or not pending['damage_queue'] or pending['damage_queue'][0][0]!=idx:
                raise ValueError('Battle damage is no longer pending.')
            allocation={key:options[int(choice)][key] for key in ('killed_healthy','wounded','killed_injured','killed_humans')}
            _,damage,retreat=pending['damage_queue'].pop(0)
            if allocation['killed_humans']:
                e['region'].human_token=(e['region'].human_token or 0)-allocation['killed_humans'] or None
            pending['damage_results'][idx]=self.apply_combat_damage(idx,e['region'],damage,retreat,allocation)
            self.events.pop()
            self.battle_context['deadline']=None
            self.continue_combat_damage()
        else:
            targets=self.event_options(e)
            if choice=='pass' and (kind=='retaliate' or not targets): self.events.pop(); return
            r=self.region(data.get('region'))
            if r not in targets: raise ValueError('Target is not adjacent.')
            if kind=='insecure':
                if choice!='free': raise ValueError('Launch the mandatory free strike.')
                self.events.pop(); self.strike(r,idx)
            else:
                if choice=='token' and p.nuke_tokens_unspent>0: p.nuke_tokens_unspent-=1
                elif choice=='build' and self.nuke_supply()>0 and p.pay(NUKE_COST,data.get('payment')): p.nuke_tokens_total+=1; self.update_nukiest()
                elif choice=='pocket' and self.spy_ready(idx,'Pocket Nuke'): self.consume_spy(idx,'Pocket Nuke')
                else: raise ValueError('No such retaliation available.')
                # Retain this window so additional affordable retaliations are possible.
                self.strike(r,idx,choice=='pocket')
        if kind!='battle_damage':
            if not self.events: self.status='Reaction resolved. Continue the turn.'
            elif self.events[-1]['kind']=='battle': self.status='Both sides remain. Attacker must continue or retreat.'

    def auto_event(self):
        e=self.events[-1]; idx=e['idx']; p=self.players[idx]; kind=e['kind']; data={'choice':'pass'}
        if kind=='regen': data={'choice':'before'}
        elif kind=='strike': data={'choice':'hack' if self.spy_ready(idx,'Hacking') and not p.has_mutation('Radioactive') else 'accept'}
        elif kind=='hospital': data={'choice':'play'}
        elif kind=='battle':
            r=e['region']; d=e['defender']; defense=(r.total_herds(d) if d is not None else 0)+(r.human_token or 0)
            can_retreat=e['origin'] is not None or self.find_retreat_region(r,idx) is not None
            data={'choice':'continue' if not can_retreat or (self.battle_context['round']<4 and r.total_herds(idx)+self.armory_count(idx)>defense) else 'retreat'}
        elif kind=='battle_damage':
            data={'allocation':'0'}
        elif kind=='insecure':
            targets=self.event_options(e)
            if targets:
                r=max(targets,key=lambda r:(r.controlling_player()!=idx, (r.human_token or 0)+sum(r.total_herds(i) for i in range(len(self.players)) if i!=idx)))
                data={'choice':'free','region':f'{r.q},{r.r}'}
        # AI declines optional retaliation to avoid runaway exchanges.
        self.resolve_event(idx,data)

    def steal_random_resource(self, victim_idx, thief_idx):
        victim = self.players[victim_idx]
        thief = self.players[thief_idx]
        possible = [r for r in RESOURCE_TYPES for _ in range(victim.resources[r])]
        if not possible:
            return None
        resource = random.choice(possible)
        victim.resources[resource] -= 1
        thief.resources[resource] += 1
        return resource

    def richest_opponent(self, idx):
        opponents = [i for i in range(len(self.players)) if i != idx and self.players[i].total_resources() > 0]
        if not opponents:
            return None
        return max(opponents, key=lambda i: self.players[i].total_resources())

    def ai_take_action(self, idx):
        p = self.players[idx]
        for card in ('Hacking','Field Hospital'):
            if self.exchange_spy(idx,card): return f'exchanged {card}'

        # Play VP spy if it helps or random.
        vp_spies = [c for c in p.spy_cards if c.endswith("VP")]
        if self.phase in ("Actions", "Discard") and vp_spies and (self.visible_vp(idx) + 1 >= self.target_vp or random.random() < 0.25):
            self.play_spy_card(vp_spies[0], idx)
            return f"played {vp_spies[0]}"

        # Build Armory if possible.
        armory_options = [r for r in self.controlled_by(idx) if r.barn_owner == idx]
        if armory_options and self.armory_count(idx) < MAX_ARMORIES_PER_PLAYER and p.can_afford(ARMORY_COST):
            target = max(armory_options, key=lambda r: len(self.enemy_or_human_neighbors(r, idx)))
            p.pay(ARMORY_COST)
            target.barn_owner = None
            target.armory_owner = idx
            return "upgraded Armory"

        # Build Barn.
        barn_options = [r for r in self.controlled_by(idx) if r.barn_owner is None and r.armory_owner is None]
        if barn_options and self.barn_count(idx) < MAX_BARNS_PER_PLAYER and p.can_afford(BARN_COST):
            target = max(barn_options, key=lambda r: self.region_value(r))
            p.pay(BARN_COST)
            target.barn_owner = idx
            return "built Barn"

        # Build Nuke.
        if self.nuke_supply()>0 and p.can_afford(NUKE_COST) and random.random() < 0.45:
            p.pay(NUKE_COST)
            p.nuke_tokens_total += 1
            p.nuke_tokens_unspent += 1
            self.update_nukiest()
            return "built Nuke"

        # Launch Nuke.
        if self.phase in ("Actions", "Discard") and p.nuke_tokens_unspent > 0 and random.random() < 0.28:
            target = self.ai_choose_nuke_target(idx)
            if target:
                p.nuke_tokens_unspent -= 1
                self.apply_nuke_damage(target, idx)
                return "launched Nuke"

        # Buy spy.
        if p.can_afford(SPY_COST) and self.spy_deck and random.random() < 0.35:
            self.buy_spy(idx)
            return "bought Spy"

        # Trade to complete a useful cost.
        trade_log = self.ai_trade(idx)
        if trade_log:
            return trade_log

        useful = [c for c in p.spy_cards if c in ("Thievery", "Propaganda", "Double Agent", "Pocket Nuke") or (c == "Field Hospital" and any(r.injured_herds.get(idx, 0) for r in self.regions)) or (c == "Blackmail" and any(self.visible_vp(i) > self.visible_vp(idx) for i in range(len(self.players))))]
        if useful and random.random() < .65:
            for c in useful:
                if self.play_spy_card(c,idx): return f"played {c}"
        if self.phase != "Actions": return None
        # Attack/move.
        attack = self.ai_choose_move_or_attack(idx)
        if attack:
            source, target, count = attack
            self.move_or_attack(idx, source, target, count)
            return "moved/attacked"

        return None

    def ai_trade(self, idx):
        p = self.players[idx]
        rate = 2 if p.has_mutation("Hyper-Intelligent") else TRADE_RATE
        surplus = [r for r in RESOURCE_TYPES if p.resources[r] >= rate]
        if not surplus:
            return None
        costs = [NUKE_COST, ARMORY_COST, BARN_COST, SPY_COST]
        give = max(surplus, key=lambda r: p.resources[r])
        for cost in costs:
            missing = [r for r, amt in cost.items() if p.resources[r] < amt]
            if len(missing) == 1 and missing[0] != give:
                receive = missing[0]
                p.resources[give] -= rate
                p.resources[receive] += 1
                return f"traded {rate}:1"
        return None

    def ai_choose_move_or_attack(self, idx):
        candidates = []
        owned_resources = {r.resource for r in self.controlled_by(idx)}
        for source in self.controlled_by(idx):
            herds = sum(self.ready_herds(source,idx))
            if herds <= 0:
                continue
            for target in self.movement_targets(source, idx):
                owner = target.controlling_player()
                if owner == idx:
                    continue
                count = min(5, herds, max(1,source.total_herds(idx)-1))
                defense = (target.human_token if target.human_revealed else 2) if target.human_token is not None else (target.total_herds(owner) if owner is not None else 0)
                strength = count * .5 + self.armory_count(idx)
                score = self.region_value(target) + (3 if target.resource not in owned_resources else 0)
                score += 2 if owner is not None else 0
                score += (strength - defense) * 2.5
                if owner is not None:
                    score -= self.armory_count(owner) * 1.5
                if defense == 0 or (owner is None and self.players[idx].has_mutation('Adorable')):
                    score += 3
                    count = 1
                elif self.ai_difficulty == 'hard':
                    count = min(herds, max(1, source.total_herds(idx)-1))
                    opposing_bonus = self.armory_count(owner) if owner is not None else 0
                    defense = (target.total_herds(owner) if owner is not None else 0) + ((target.human_token if target.human_revealed else 2) if target.human_token is not None else 0)
                    if count + 2*self.armory_count(idx) < defense + 2*opposing_bonus:
                        continue
                    score += 2*(count*.5+self.armory_count(idx)-defense*.5-opposing_bonus)
                candidates.append((score + random.random(), source, target, count))
        if not candidates:
            return None
        _, source, target, count = random.choice(candidates) if self.ai_difficulty == 'easy' else max(candidates, key=lambda item: item[0])
        return source, target, count

    def ai_choose_nuke_target(self, idx):
        targets = []
        for region in self.regions:
            if not any(n.controlling_player() == idx for n in self.neighbors(region)):
                continue
            controller = region.controlling_player()
            if controller == idx:
                continue
            score = region.human_token or 0
            if controller is not None:
                score += region.total_herds(controller) + self.visible_vp(controller)
            if region.barn_owner is not None or region.armory_owner is not None:
                score += 2
            targets.append((score + random.random(), region))
        if not targets:
            return None
        return max(targets, key=lambda x: x[0])[1]

    def enemy_or_human_neighbors(self, region, idx):
        return [n for n in self.neighbors(region) if n.human_token is not None or (n.controlling_player() is not None and n.controlling_player() != idx)]

    def ai_choose_resource_need(self, idx):
        p = self.players[idx]
        # Prefer missing resource for nuke/armory/barn.
        for cost in [NUKE_COST, ARMORY_COST, BARN_COST, SPY_COST]:
            missing = [r for r, amt in cost.items() if p.resources[r] < amt]
            if missing:
                return random.choice(missing)
        return random.choice(RESOURCE_TYPES)

    def update_nukiest(self):
        best_total = max(p.nuke_tokens_total for p in self.players)
        if best_total <= 0:
            self.nukiest_owner = None
            return
        leaders = [i for i, p in enumerate(self.players) if p.nuke_tokens_total == best_total]
        if self.nukiest_owner not in leaders:
            self.nukiest_owner = leaders[0]

    def region_value(self, region):
        return {"Plutonium": 5, "Weapons": 4, "Brick": 3, "Wood": 3, "Wheat": 2}.get(region.resource, 1)

    @staticmethod
    def random_terrain():
        terrain=REGION_TYPES*5; random.shuffle(terrain)
        return terrain

    @staticmethod
    def island_terrain(randomize=False):
        major=[REGION_TYPES[2],REGION_TYPES[3],REGION_TYPES[4]]*5
        core=[*major,REGION_TYPES[0],REGION_TYPES[1]]
        if randomize:
            random.shuffle(core)
        layout=dict(zip(ISLAND_CORE_COORDS,core))
        for peninsula in ISLAND_PENINSULA_COORDS:
            layout[peninsula[0]]=REGION_TYPES[0]
            layout[peninsula[1]]=REGION_TYPES[1]
        return [layout[coordinate] for coordinate in ISLAND_COORDS]

    @staticmethod
    def map_shape_data(shape_index):
        if type(shape_index) is not int or not 0 <= shape_index < MAP_SHAPE_COUNT:
            raise ValueError("Invalid map shape.")
        return MAP_SHAPES[shape_index]

    def __init__(self, slots, terrain=None, draft=False, turn_order_mode="default", battle_wait_mode="active", map_shape_index=0, mutation_count=1, allow_duplicate_mutations=False, double_mutation_switch=False, ai_difficulty="normal", player_trading=False, target_vp=TARGET_VP, factions=None):
        names=[species for species,_,_ in SPECIES]
        factions=names if factions is None else factions
        if not isinstance(factions,(list,tuple)) or not 2<=len(factions)<=len(names) or any(not isinstance(name,str) or name not in names for name in factions) or len(set(factions))!=len(factions):
            raise ValueError("Choose two to four distinct factions.")
        if any(name not in factions for name in slots): raise ValueError("A player has an inactive faction.")
        if turn_order_mode not in TURN_ORDER_MODES: raise ValueError("Invalid turn order mode.")
        if battle_wait_mode not in BATTLE_WAIT_MODES: raise ValueError("Invalid battle response mode.")
        if ai_difficulty not in ('easy','normal','hard'): raise ValueError("Invalid AI difficulty.")
        if type(player_trading) is not bool: raise ValueError("Invalid player trading setting.")
        if type(target_vp) is not int or not TARGET_VP <= target_vp <= 20: raise ValueError("Invalid victory point target.")
        if not draft and turn_order_mode != "default": raise ValueError("Dice-based turn order requires pre-game setup.")
        if type(mutation_count) is not int or not 1 <= mutation_count <= 4 or (not allow_duplicate_mutations and mutation_count * len(factions) + int(draft) > len(MUTATIONS)):
            raise ValueError("Invalid mutation distribution.")
        if type(allow_duplicate_mutations) is not bool or type(double_mutation_switch) is not bool:
            raise ValueError("Invalid mutation settings.")
        self.ai_difficulty=ai_difficulty; self.player_trading=player_trading; self.target_vp=target_vp; self.map_shape_index=map_shape_index
        _,self.map_coordinates,self.map_starting_coordinates=self.map_shape_data(map_shape_index)
        self.turn_order_mode=turn_order_mode; self.battle_wait_mode=battle_wait_mode; self.turn_order=list(range(len(factions))); self.turn_order_rolls=None; self.round_roll=None
        self.mutation_count=mutation_count; self.allow_duplicate_mutations=allow_duplicate_mutations; self.double_mutation_switch=double_mutation_switch; self.mutations_assigned=False
        self.players = [Player(species, color, icon, player_name=slots.get(species), is_ai_slot=species not in slots) for species,color,icon in SPECIES if species in factions]
        self.turn_number=1; self.current_player_index=0; self.phase='Preparation'; self.game_over=False; self.winner=None
        self.turn_log=[]; self.last_roll_text='The farms are ready.'; self.status='Prepare your herds.'; self.nukiest_owner=None; self.turn_attacked_regions=set(); self.pending_dice=None
        self.roll_game_id=uuid4().hex; self.roll_serial=0; self.roll_notice=None
        self.spy_deck=SPY_DECK_TEMPLATE[:]; random.shuffle(self.spy_deck)
        self.battle_context=None; self.last_battle=None; self.battle_serial=0; self.battle_reports={}
        self.trade_offer=None; self.trade_counters={}; self.trade_serial=0; self.ai_trade_attempts=set()
        self.events=[]; self.nuked_regions=set(); self.nuke_reports=[[] for _ in self.players]; self.nuke_report_serial=0; self.ready={}; self.flying_open=False; self.blackmail=None; self.turn_start_owners={}
        terrain=self.random_terrain() if terrain is None else list(terrain)
        if sorted(terrain)!=sorted(REGION_TYPES*5): raise ValueError("Invalid terrain layout.")
        if len(self.map_coordinates) != len(terrain): raise ValueError("Invalid map shape.")
        self.regions=[Region(q,r,*kind) for (q,r),kind in zip(self.map_coordinates,terrain)]
        self.region_lookup={(r.q,r.r):r for r in self.regions}
        self.setup = None
        if draft:
            roll_size=2 if double_mutation_switch else 1
            self.phase='Setup'; self.status=f'Roll {roll_size} six-sided dice to determine starting-position selection order.'
            self.setup={'stage':'roll','roll_size':roll_size,**self.new_order_roll(),'doubles':[], 'choices':{}}
            self.advance_setup()
        else:
            self.finish_setup(dict(enumerate(self.starting_coords()[:len(self.players)])))

    def finish_setup(self, choices):
        if self.turn_order_mode != 'default':
            self.turn_order=self.setup['order'][:]
            self.turn_order_rolls=[self.setup['rolls'][i][:] for i in range(len(self.players))]
        if self.setup is not None and not self.mutations_assigned:
            self.setup['stage']='mutation_choose'
            self.setup['choices']=choices.copy()
            self.setup['mutation_pending']=self.setup['order'][:]
            self.setup['mutation_offer']=None
            self.advance_mutation_choices()
            return
        if not self.mutations_assigned:
            self.assign_mutations()
        self.finish_mutation_choices(choices)

    def finish_mutation_choices(self, choices):
        eligible=[]
        if self.double_mutation_switch and self.setup is not None:
            eligible=[i for i in self.setup['order'] if i in self.setup['doubles'] and not self.players[i].is_ai_slot]
        if eligible:
            self.setup['stage']='mutation_switch'
            self.setup['choices']=choices.copy()
            self.setup['switch_pending']=eligible
            self.setup['switch_offer']=None
            self.status=f'{self.players[eligible[0]].species}: choose whether to switch a mutation.'
            return
        self.complete_setup(choices)

    def complete_setup(self, choices):
        self.place_human_tokens()
        for i in range(len(self.players)):
            self.place_starting_building_and_herds(i,self.region_lookup[choices[i]])
            # Starting resource compensation follows the actual first-round position.
            for _ in range(max(0,self.turn_order.index(i)-1)): self.players[i].gain(random.choice(RESOURCE_TYPES))
        self.turn_start_owners={r:r.controlling_player() for r in self.regions}
        self.setup=None
        self.add_log(f'The uprising begins. First to {self.target_vp} VP wins.')
        self.begin_ordered_round()

    def begin_ordered_round(self):
        self.current_player_index=self.turn_order[0]
        self.add_log(f'Round {self.turn_number} turn order: '+ ' → '.join(self.players[i].species for i in self.turn_order))
        self.begin_player_turn()

    def begin_player_turn(self):
        idx=self.current_player_index
        self.expire_ineligible_trades()
        self.turn_start_owners={r:r.controlling_player() for r in self.regions}
        self.phase='Preparation'; self.pending_dice=None; self.status=f'{self.current_player.display_name}: preparation.'
        scored=[]
        for region,owner in self.turn_start_owners.items():
            if region.turmoil and owner==idx:
                region.turmoil=False
                self.players[idx].vp_tokens+=1
                scored.append(f'{region.q},{region.r}')
        if scored:
            self.status+=f' Earned {len(scored)} conquest VP from Turmoil at {", ".join(scored)}.'
            self.add_log(f'{self.current_player.display_name} earned {len(scored)} conquest VP from Turmoil at {", ".join(scored)}.')
            self.check_winner()

    def new_order_roll(self):
        indices=list(range(len(self.players)))
        return {'rolls':{i:[] for i in indices},'scores':{i:[] for i in indices},'round_players':indices[:],'resolved_scores':{},'pending':indices[:], 'order':[]}

    def advance_order_rolls(self,d):
        while True:
            for i in list(d['pending']):
                if self.players[i].is_ai_slot:
                    self.record_order_roll(d,i)
            if d['pending']: return False
            groups={}
            for i in d['round_players']: groups.setdefault(d['scores'][i][-1],[]).append(i)
            tied=[]
            for score,group in groups.items():
                if len(group)>1:
                    tied.extend(group)
                else:
                    d['resolved_scores'][group[0]]=score
            d['pending']=tied
            if not d['pending']:
                d['order']=sorted(range(len(self.players)),key=lambda i:tuple(d['scores'][i])); return True
            d['round_players']=tied[:]
            self.status='Tie! Only tied factions roll again.'

    def record_order_roll(self,d,idx):
        dice=[random.randint(1,6) for _ in range(d.get('roll_size',1))]
        d['rolls'][idx].extend(dice)
        d['scores'][idx].append(sum(dice))
        if d.get('roll_size')==2 and len(d['scores'][idx])==1 and dice[0]==dice[1]:
            d.setdefault('doubles',[]).append(idx)
        d['pending'].remove(idx)

    def advance_round_roll(self):
        d=self.round_roll
        if d is None or not self.advance_order_rolls(d): return
        self.turn_order=d['order'][:]
        self.turn_order_rolls=[d['rolls'][i][:] for i in range(len(self.players))]
        self.round_roll=None
        self.begin_ordered_round()

    def round_roll_action(self,idx,action):
        d=self.round_roll
        if action!='round_roll' or self.players[idx].is_ai_slot or idx not in d['pending']:
            raise ValueError('Wait for your round-order roll.')
        self.record_order_roll(d,idx)
        self.advance_round_roll()

    def round_roll_snapshot(self):
        d=self.round_roll
        if d is None: return None
        return dict(rolls=[d['rolls'][i][:] for i in range(len(self.players))],pending=d['pending'][:])

    def advance_setup(self):
        d=self.setup
        if d['stage']=='mutation_choose':
            self.advance_mutation_choices()
            return
        if d['stage']=='mutation_switch':
            self.advance_mutation_switches()
            return
        if d['stage']=='roll':
            if not self.advance_order_rolls(d): return
            d['stage']='choose'
        while len(d['choices'])<len(self.players):
            i=d['order'][len(d['choices'])]
            self.status=f'{self.players[i].species}: choose an unclaimed starting position.'
            if not self.players[i].is_ai_slot: return
            available=[c for c in self.starting_coords() if c not in d['choices'].values()]
            d['choices'][i]=random.choice(available)
        self.add_log('Starting-position selection order: '+', '.join(f'{self.players[i].species} ({" / ".join(map(str,d["rolls"][i]))})' for i in d['order']))
        self.finish_setup(d['choices'])

    def advance_mutation_choices(self):
        d=self.setup
        while d['mutation_pending']:
            idx=d['mutation_pending'][0]
            if d['mutation_offer'] is None:
                assigned={name for player in self.players for name in self.mutation_names(player)}
                available=MUTATIONS if self.allow_duplicate_mutations else [name for name in MUTATIONS if name not in assigned]
                d['mutation_offer']=random.sample(available,self.mutation_count+1)
            if not self.players[idx].is_ai_slot:
                self.status=f'{self.players[idx].species}: choose {self.mutation_count} mutation{"s" if self.mutation_count != 1 else ""}.'
                return
            self.keep_mutations(idx,random.sample(d['mutation_offer'],self.mutation_count))
        self.mutations_assigned=True
        self.finish_mutation_choices(d['choices'])

    def keep_mutations(self,idx,selected):
        d=self.setup
        if (not isinstance(selected,list) or len(selected)!=self.mutation_count
                or any(not isinstance(name,str) for name in selected)
                or len(set(selected))!=len(selected)
                or any(name not in d['mutation_offer'] for name in selected)):
            raise ValueError(f'Choose exactly {self.mutation_count} of your offered mutations.')
        self.players[idx].mutation=selected[0] if self.mutation_count==1 else selected[:]
        d['mutation_pending'].pop(0)
        d['mutation_offer']=None

    def advance_mutation_switches(self):
        d=self.setup
        while d is not None and d['stage']=='mutation_switch':
            offer=d['switch_offer']
            if offer is not None and self.players[offer['target']].is_ai_slot:
                d['switch_offer']=None
                d['switch_pending'].pop(0)
                continue
            if not d['switch_pending']:
                choices=d['choices']
                self.complete_setup(choices)
                return
            current=d['switch_pending'][0]
            if not self.players[current].is_ai_slot:
                self.status=f'{self.players[current].species}: choose whether to switch a mutation.'
                return
            d['switch_pending'].pop(0)

    @staticmethod
    def mutation_names(player):
        return list(player.mutation) if isinstance(player.mutation,(list,tuple)) else ([player.mutation] if player.mutation else [])

    def replace_mutation(self,player_index,old,new):
        names=self.mutation_names(self.players[player_index])
        names[names.index(old)]=new
        self.players[player_index].mutation=names[0] if len(names)==1 else names

    def setup_mutation_switch(self,idx,action,data):
        d=self.setup
        offer=d['switch_offer']
        if offer is not None:
            if action!='mutation_switch_response' or idx!=offer['target']:
                raise ValueError('Wait for the other player to accept or decline the mutation swap.')
            choice=data.get('choice')
            if choice not in ('accept','decline'):
                raise ValueError('Accept or decline the mutation swap.')
            if choice=='accept':
                self.replace_mutation(offer['proposer'],offer['proposer_mutation'],offer['target_mutation'])
                self.replace_mutation(offer['target'],offer['target_mutation'],offer['proposer_mutation'])
                self.add_log(f'{self.players[offer["proposer"]].species} and {self.players[offer["target"]].species} swapped mutations.')
            else:
                self.add_log(f'{self.players[idx].species} declined a mutation swap.')
            d['switch_offer']=None
            d['switch_pending'].pop(0)
            self.advance_mutation_switches()
            return
        if action!='mutation_switch' or not d['switch_pending'] or idx!=d['switch_pending'][0]:
            raise ValueError('Wait for your doubles mutation-switch opportunity.')
        choice=data.get('choice')
        if choice=='keep':
            d['switch_pending'].pop(0)
            self.advance_mutation_switches()
            return
        current_mutation=data.get('mutation')
        own=self.mutation_names(self.players[idx])
        if current_mutation not in own:
            raise ValueError('Choose one of your mutations to switch.')
        if choice=='bank':
            assigned={name for player in self.players for name in self.mutation_names(player)}
            available=[name for name in MUTATIONS if name not in assigned]
            if not available:
                raise ValueError('No unassigned mutation is available in the bank.')
            replacement=random.choice(available)
            self.replace_mutation(idx,current_mutation,replacement)
            self.add_log(f'{self.players[idx].species} drew {replacement} from the mutation bank.')
            d['switch_pending'].pop(0)
            self.advance_mutation_switches()
            return
        if choice=='player':
            target=data.get('target')
            if type(target) is not int or not 0<=target<len(self.players) or target==idx or self.players[target].is_ai_slot:
                raise ValueError('Choose another human player to propose a mutation swap to.')
            target_mutation=data.get('target_mutation')
            if target_mutation not in self.mutation_names(self.players[target]) or target_mutation==current_mutation:
                raise ValueError('Choose a different mutation held by that player.')
            d['switch_offer']=dict(proposer=idx,target=target,proposer_mutation=current_mutation,target_mutation=target_mutation)
            self.status=f'{self.players[target].species}: accept or decline a mutation swap.'
            return
        raise ValueError('Choose the bank, another player, or keep your mutations.')

    def setup_action(self, idx, action, data):
        d=self.setup
        if self.players[idx].is_ai_slot: raise ValueError('AI faction.')
        if d['stage']=='mutation_choose':
            if action!='mutation_choose' or idx!=d['mutation_pending'][0]:
                raise ValueError('Wait for your mutation selection.')
            self.keep_mutations(idx,data.get('mutations'))
            self.advance_mutation_choices()
            return
        if d['stage']=='mutation_switch':
            self.setup_mutation_switch(idx,action,data)
            return
        if action=='setup_roll' and d['stage']=='roll' and idx in d['pending']:
            self.record_order_roll(d,idx)
        elif action=='setup_choose' and d['stage']=='choose' and idx==d['order'][len(d['choices'])]:
            r=self.region(data.get('region')); coord=(r.q,r.r)
            if coord not in self.starting_coords() or coord in d['choices'].values(): raise ValueError('Choose an unclaimed starting position.')
            d['choices'][idx]=coord
        else: raise ValueError('Wait for your setup roll or starting-position selection.')
        self.advance_setup()

    def setup_snapshot(self, viewer=None):
        if self.setup is None: return None
        d=self.setup
        choices={str(i):f'{q},{r}' for i,(q,r) in d['choices'].items()}
        current=(d['switch_offer']['target'] if d['switch_offer'] else d['switch_pending'][0]) if d['stage']=='mutation_switch' and (d['switch_offer'] or d['switch_pending']) else d['mutation_pending'][0] if d['stage']=='mutation_choose' else d['order'][len(d['choices'])] if d['stage']=='choose' else None
        return dict(stage=d['stage'],rolls=[d['rolls'][i][:] for i in range(len(self.players))],pending=d['pending'][:],order=d['order'][:],choices=choices,current=current,doubles=d.get('doubles',[])[:],switch_pending=d.get('switch_pending',[])[:],switch_offer=d.get('switch_offer'),mutation_offer=d['mutation_offer'][:] if d['stage']=='mutation_choose' and viewer is not None and viewer==current else None)

    def check_winner(self, silent=False):
        self.update_nukiest()
        if not self.game_over and not self.events and self.battle_context is None:
            for i,p in enumerate(self.players):
                if self.visible_vp(i)>=self.target_vp:
                    self.game_over=True; self.winner=i; self.status=f'{p.display_name} wins!'; self.add_log(self.status); break
        return self.game_over

    def advance_turn(self):
        if self.check_winner(): return
        self.current_player.fresh_spies.clear(); self.nuked_regions.clear(); self.flying_open=False; self.ready={}; self.blackmail=None; self.ai_trade_attempts.clear()
        self.turn_attacked_regions.clear()
        for r in self.regions: r.attacked_this_turn=False
        pos=self.turn_order.index(self.current_player_index)
        if pos==len(self.turn_order)-1:
            self.turn_number+=1
            if self.turn_order_mode=='each_round':
                self.phase='Initiative'; self.pending_dice=None; self.status=f'Round {self.turn_number}: roll to determine turn order.'
                self.round_roll=self.new_order_roll(); self.advance_round_roll()
            else: self.begin_ordered_round()
        else:
            self.current_player_index=self.turn_order[pos+1]
            self.begin_player_turn()

    def region(self,key):
        if not isinstance(key,str): raise ValueError('Choose a region.')
        try: r=self.region_lookup[tuple(map(int,key.split(',')))]
        except (KeyError,ValueError): raise ValueError('Invalid region.') from None
        return r

    def resource_production_counts(self, idx):
        own=self.controlled_by(idx); counts={}
        for resource in RESOURCE_TYPES:
            matching={r for r in own if r.resource==resource}
            if self.players[idx].has_mutation('Parasitic'):
                matching.update(n for r in own for n in self.neighbors(r) if n.controlling_player() not in (None,idx) and n.resource==resource)
            counts[resource]=len(matching)
        return counts

    def finish_production(self, dice, chosen):
        idx=self.current_player_index
        lines=['Resource dice: '+' + '.join(dice),'Resolved as: '+' + '.join(chosen)]
        player_gains=[]; lucky_bonuses=[]
        for i,p in enumerate(self.players):
            gained={r:0 for r in RESOURCE_TYPES}; production=self.resource_production_counts(i)
            for resource in chosen:
                amount=production[resource]
                p.gain(resource,amount); gained[resource]+=amount
            lines.append(p.species+': '+(', '.join(f'+{n} {r}' for r,n in gained.items() if n) or 'no resources'))
            player_gains.append(gained); lucky_bonuses.append({r:0 for r in RESOURCE_TYPES})
        for i,p in enumerate(self.players):
            if i!=idx and p.has_mutation('Lucky') and 'Wild' in dice:
                r=random.choice(RESOURCE_TYPES); n=dice.count('Wild'); p.gain(r,n); player_gains[i][r]+=n; lucky_bonuses[i][r]+=n; lines.append(f'{p.species}: Lucky bonus +{n} {r}.')
        self.roll_serial+=1
        self.roll_notice=dict(
            id=self.roll_serial, game_id=self.roll_game_id, roller=idx, dice=list(dice), resolved=list(chosen),
            players=[dict(index=i,species=p.species,gains={r:n for r,n in player_gains[i].items() if n},
                          lucky_bonus={r:n for r,n in lucky_bonuses[i].items() if n})
                     for i,p in enumerate(self.players)])
        self.last_roll_text='\n'.join(lines); self.add_log(f'{self.current_player.display_name} produced {" + ".join(chosen)}.')
        self.pending_dice=None; self.phase='Discard'; self.status='Production complete. Build, trade or end turn.'
        if dice[0]==dice[1]:
            for i,p in enumerate(self.players):
                if p.has_mutation('Insecure') and self.nuke_targets(i): self.events.append({'kind':'insecure','idx':i})

    def perform_resource_roll(self,idx):
        p=self.players[idx]
        dice=[self.ai_choose_resource_need(idx) for _ in range(2)] if p.has_mutation('Lucky') else random.choices(RESOURCE_DIE_FACES,k=2)
        wild=self.ai_choose_resource_need(idx) if 'Wild' in dice else None
        self.finish_production(dice,[wild if d=='Wild' else d for d in dice])

    def spy_score(self,idx): return self.visible_vp(idx)-len(self.players[idx].played_spy_vp)

    def eligible_victims(self,idx): return [i for i in range(len(self.players)) if i!=idx and self.spy_score(i)>self.spy_score(idx)]

    def play_spy_card(self,card,player_idx,target_region=None,resource=None,victim=None,choices=None):
        p=self.players[player_idx]; eligible=self.eligible_victims(player_idx)
        if not self.spy_ready(player_idx,card) or card not in SPY_CARD_LIBRARY or card=='Hacking': return False
        if card=='Pocket Nuke':
            target_region=target_region or self.ai_choose_nuke_target(player_idx)
            if target_region not in self.nuke_targets(player_idx): return False
        if card=='Blackmail':
            if not eligible or (victim is not None and victim not in eligible): return False
            v=victim if victim is not None else max(eligible,key=self.spy_score); other=self.players[v]
            if choices is None:
                if not p.is_ai_slot: return False
                choices=[r for r in RESOURCE_TYPES for _ in range(other.resources[r])][:3]
            if not isinstance(choices,list) or len(choices)>3 or any(r not in RESOURCE_TYPES for r in choices) or any(choices.count(r)>other.resources[r] for r in RESOURCE_TYPES): return False
        if card=='Thievery':
            if resource is None and isinstance(choices,list) and len(choices)==3 and len(set(choices))==1: resource=choices[0]
            if resource is None and p.is_ai_slot: resource=self.ai_choose_resource_need(player_idx)
            if resource not in RESOURCE_TYPES: return False
        if card=='Propaganda':
            if resource is None and p.is_ai_slot: resource=self.ai_choose_resource_need(player_idx)
            if resource not in RESOURCE_TYPES: return False
        self.consume_spy(player_idx,card)
        if card in VP_CARDS: p.played_spy_vp.append(card)
        elif card=='Thievery': p.gain(resource,3)
        elif card=='Propaganda':
            for i,o in enumerate(self.players):
                if i!=player_idx and o.resources[resource]>0: o.resources[resource]-=1; p.gain(resource)
        elif card=='Double Agent':
            for i in eligible:
                for _ in range(2): self.steal_random_resource(i,player_idx)
        elif card=='Blackmail':
            for r in choices: other.resources[r]-=1; p.gain(r)
            self.blackmail=None
        elif card=='Field Hospital': self.heal_hospital(player_idx)
        elif card=='Pocket Nuke': self.strike(target_region,player_idx,True)
        self.add_log(f'{p.display_name} played {card}.'); return True

    def exchange_spy(self,idx,card):
        p=self.players[idx]
        if not ((p.has_mutation('Radioactive') and card=='Hacking') or (p.has_mutation('Regenerative') and card=='Field Hospital')) or card not in p.spy_cards or not self.spy_deck: return False
        self.consume_spy(idx,card); c=self.spy_deck.pop(); p.spy_cards.append(c); p.fresh_spies.append(c); return True

    def ai_step(self):
        if self.game_over or self.setup is not None or self.round_roll is not None: return
        if self.trade_ai_pending():
            if self.trade_offer is not None: self.ai_respond_to_trade()
            else: self.ai_propose_trade()
            return
        if self.battle_context and self.battle_context['stage']=='summary':
            if self.battle_ai_pending():
                self.battle_context=None
                self.status='Battle report closed. Continue the turn.'
                self.check_winner()
            return
        if self.battle_context and self.battle_context['stage']=='round':
            context=self.battle_context
            participants=[context['attacker']]+([context['defender']] if context['defender'] is not None else [])
            timed_out=self.battle_timeout_due()
            for idx in participants:
                if idx in context['ready']: continue
                if not self.players[idx].is_ai_slot and not timed_out: continue
                if idx==context['attacker']:
                    region=context['region']; defender=context['defender']
                    defense=(region.total_herds(defender) if defender is not None else 0)+(region.human_token or 0)
                    targets=self.battle_retreat_targets(context,idx)
                    can_retreat=bool(targets)
                    choice='continue' if not can_retreat or (context['round']<4 and region.total_herds(idx)+self.armory_count(idx)>defense) else 'retreat'
                    if choice=='retreat':
                        context['retreats'][idx]=[(targets[0],region.healthy_herds.get(idx,0),region.injured_herds.get(idx,0))]
                else:
                    choice='continue'
                context['ready'][idx]=choice
            if all(idx in context['ready'] for idx in participants):
                self.finish_battle_round()
            return
        if self.events:
            if self.players[self.events[-1]["idx"]].is_ai_slot or self.battle_timeout_due(): self.auto_event(); self.check_winner()
            return
        if not self.current_player.is_ai_slot: return
        idx=self.current_player_index
        if self.blackmail:
            _,v=self.blackmail; self.play_spy_card('Blackmail',idx,victim=v); self.blackmail=None
        if self.phase=='Preparation':
            before=self.total_herds(idx); buildings=self.building_count(idx)
            self.perform_preparation(idx); recruited=self.total_herds(idx)-before
            recruited_text=f'{recruited} herd'+('' if recruited==1 else 's')
            self.phase='Actions'; self.status=f'{self.current_player.display_name} prepared: {recruited_text} recruited.'
            if recruited<buildings: self.status+=' Herd supply cap prevented additional recruitment.'
            self.add_log(f'{self.current_player.display_name} recruited {recruited_text} during Preparation.')
        elif self.phase=='Actions':
            if self.flying_open:
                own=self.controlled_by(idx)
                if len(own)>1:
                    target=max(own,key=lambda r:len(self.enemy_or_human_neighbors(r,idx)))
                    for src in own:
                        if src is not target and not self.enemy_or_human_neighbors(src,idx) and src.total_herds(idx)>1: self.redistrib(idx,src,target,src.total_herds(idx)-1)
                self.flying_open=False
            for _ in range(4):
                action=self.ai_take_action(idx)
                if action: self.add_log(f'{self.current_player.display_name}: {action}.')
                if self.check_winner() or self.events or self.battle_context: return
            self.perform_resource_roll(idx)
        elif self.phase=='Discard':
            for _ in range(2):
                action=self.ai_take_action(idx)
                if action: self.add_log(f'{self.current_player.display_name}: {action}.')
                if self.check_winner() or self.events: return
            p=self.current_player
            while p.total_resources()>HAND_LIMIT: p.resources[max(RESOURCE_TYPES,key=lambda r:p.resources[r])]-=1
            self.advance_turn()
        self.check_winner()

    def player_trade_eligible(self, idx):
        return type(idx) is int and 0 <= idx < len(self.players) and idx != self.current_player_index and self.players[idx].trading_enabled

    def expire_ineligible_trades(self):
        offer=self.trade_offer
        if not offer: return
        if not self.player_trade_eligible(offer['proposer']) or (offer['target'] is not None and not self.player_trade_eligible(offer['target'])):
            self.trade_offer=None; self.trade_counters={}
            self.add_log('A player trade ended because a participant is no longer eligible.')
            return
        self.trade_counters={key:counter for key,counter in self.trade_counters.items()
            if self.player_trade_eligible(counter['proposer']) and self.player_trade_eligible(counter['target'])}
        self.finish_exhausted_trade()

    def normalize_trade_bundle(self, bundle):
        if not isinstance(bundle,dict) or any(resource not in RESOURCE_TYPES for resource in bundle):
            raise ValueError('Choose valid resource amounts for the trade.')
        normalized={}
        for resource in RESOURCE_TYPES:
            amount=bundle.get(resource,0)
            if type(amount) is not int or amount<0:
                raise ValueError('Trade quantities must be non-negative whole numbers.')
            if amount: normalized[resource]=amount
        return normalized

    def trade_can_respond(self, idx, offer):
        return self.player_trade_eligible(idx) and idx!=offer['proposer'] and idx not in offer.get('declined',set()) and (offer['target'] is None or idx==offer['target'])

    def trade_ai_pending(self):
        if not self.player_trading or self.game_over or self.setup is not None or self.round_roll is not None: return False
        if self.trade_offer is not None:
            return any(self.players[i].is_ai_slot and self.trade_can_respond(i,offer)
                for offer in [self.trade_offer,*self.trade_counters.values()] for i in range(len(self.players)))
        if self.pending_dice is not None or self.events or self.battle_context is not None or self.blackmail is not None: return False
        humans=[i for i,p in enumerate(self.players) if not p.is_ai_slot and self.player_trade_eligible(i)]
        return bool(humans) and any(p.is_ai_slot and self.player_trade_eligible(i) and i not in self.ai_trade_attempts for i,p in enumerate(self.players))

    def ai_trade_value(self, idx, holdings):
        if self.ai_difficulty=='easy': return sum(holdings.values())
        score=sum(sum(1+(0.5 if n<2 else 0) for n in range(holdings[r])) for r in RESOURCE_TYPES)
        if self.ai_difficulty=='hard':
            production=self.resource_production_counts(idx)
            score+=sum(min(holdings[r],2)/(1+production[r]) for r in RESOURCE_TYPES)
            scores=[]
            for cost in (NUKE_COST,ARMORY_COST,BARN_COST,SPY_COST):
                missing=sum(max(0,n-holdings[r]) for r,n in cost.items())
                scores.append(3/(1+missing))
            score+=max(scores)
        return score

    def ai_trade_gain(self, idx, give, receive):
        before=self.players[idx].resources
        if any(before[r]<n for r,n in give.items()): return float('-inf')
        after={r:before[r]-give.get(r,0)+receive.get(r,0) for r in RESOURCE_TYPES}
        return self.ai_trade_value(idx,after)-self.ai_trade_value(idx,before)

    def ai_propose_trade(self):
        for idx,p in enumerate(self.players):
            if not p.is_ai_slot or not self.player_trade_eligible(idx) or idx in self.ai_trade_attempts: continue
            self.ai_trade_attempts.add(idx)
            targets=[i for i,other in enumerate(self.players) if not other.is_ai_slot and self.player_trade_eligible(i)]
            candidates=[(self.ai_trade_gain(idx,{give:1},{receive:1}),give,receive)
                for give in RESOURCE_TYPES if p.resources[give]>=2
                for receive in RESOURCE_TYPES if receive!=give and p.resources[receive]<p.resources[give]]
            if not targets or not candidates: return
            if self.ai_difficulty=='easy': _,give,receive=random.choice(candidates)
            else:
                gain,give,receive=max(candidates)
                if gain<=0: return
            self.trade_action(idx,'player_trade_offer',{'target':random.choice(targets),'give':{give:1},'receive':{receive:1}})
            return

    def ai_respond_to_trade(self):
        for offer in [*self.trade_counters.values(),self.trade_offer]:
            for idx,p in enumerate(self.players):
                if not p.is_ai_slot or not self.trade_can_respond(idx,offer): continue
                give=offer['receive']; receive=offer['give']
                gain=self.ai_trade_gain(idx,give,receive)
                if gain>=0:
                    self.trade_action(idx,'player_trade_accept',{'offer_id':offer['id']})
                    return
                if offer is self.trade_offer and sum(give.values())>1:
                    for resource in RESOURCE_TYPES:
                        if give.get(resource,0):
                            counter=give.copy(); counter[resource]-=1
                            if not counter[resource]: del counter[resource]
                            if counter and self.ai_trade_gain(idx,counter,receive)>=0:
                                self.trade_action(idx,'player_trade_counter',{'offer_id':offer['id'],'give':counter,'receive':receive})
                                offer['declined'].add(idx)
                                return
                self.trade_action(idx,'player_trade_reject',{'offer_id':offer['id']})
                return

    def finish_exhausted_trade(self):
        offer=self.trade_offer
        if offer and not self.trade_counters and not any(self.trade_can_respond(i,offer) for i in range(len(self.players))):
            self.trade_offer=None
            self.add_log('Player trade declined by all eligible players.')

    def trade_action(self, idx, action, data):
        def require(condition,msg):
            if not condition: raise ValueError(msg)
        require(self.player_trading,'Player trading is disabled.')
        if action=='player_trade_offer':
            require(self.trade_offer is None,'Another player trade is already pending.')
            require(self.setup is None and self.round_roll is None and self.pending_dice is None and not self.events and self.battle_context is None and self.blackmail is None,'Player trades are unavailable during a setup, battle or reaction.')
            require(self.player_trade_eligible(idx),'Only a player outside the active turn may trade with another player.')
            give=self.normalize_trade_bundle(data.get('give')); receive=self.normalize_trade_bundle(data.get('receive'))
            require(sum(give.values())>0 and sum(receive.values())>0,'Both sides of the offer must include at least one resource.')
            require(all(self.players[idx].resources[r]>=n for r,n in give.items()),'You do not have enough resources for that offer.')
            target=data.get('target')
            if target is not None:
                require(type(target) is int and self.player_trade_eligible(target) and target!=idx,'Choose another player who is not taking the active turn.')
                recipients=[target]
            else:
                recipients=[i for i in range(len(self.players)) if self.player_trade_eligible(i) and i!=idx]
            require(bool(recipients),'No eligible players are available for this offer.')
            self.trade_serial+=1
            self.trade_offer=dict(id=self.trade_serial,proposer=idx,target=target,broadcast=target is None,counter=False,give=give,receive=receive,declined=set())
            self.trade_counters={}
            if target is None:
                self.add_log('A public player trade is pending.')
            return
        base=self.trade_offer
        require(base is not None,'There is no player trade to respond to.')
        offer_id=data.get('offer_id',base['id'])
        require(type(offer_id) is int,'Invalid trade offer.')
        offer=next((x for x in [base,*self.trade_counters.values()] if x['id']==offer_id),None)
        require(offer is not None,'That trade offer is no longer available.')
        slot=next((key for key,value in self.trade_counters.items() if value is offer),None)
        if action=='player_trade_cancel':
            require(idx==offer['proposer'],'Only the offeror may cancel this trade.')
            if offer is base: self.trade_offer=None; self.trade_counters={}
            else: del self.trade_counters[slot]; self.finish_exhausted_trade()
            if offer['broadcast']:
                self.add_log('Public player trade cancelled.')
            return
        require(self.trade_can_respond(idx,offer),'You are not eligible to respond to this trade.')
        if action=='player_trade_reject':
            if offer is base: offer['declined'].add(idx)
            else: del self.trade_counters[slot]
            if offer['broadcast']:
                self.add_log(f'{self.players[idx].species} declined the public player trade.')
            self.finish_exhausted_trade()
            return
        if action=='player_trade_counter':
            give=self.normalize_trade_bundle(data.get('give')); receive=self.normalize_trade_bundle(data.get('receive'))
            require(sum(give.values())>0 and sum(receive.values())>0,'Both sides of the counteroffer must include at least one resource.')
            require(all(self.players[idx].resources[r]>=n for r,n in give.items()),'You do not have enough resources for that counteroffer.')
            proposer=offer['proposer']
            self.trade_serial+=1
            counter_slot=idx if offer is base else slot
            self.trade_counters[counter_slot]=dict(id=self.trade_serial,proposer=idx,target=proposer,broadcast=False,counter=True,give=give,receive=receive)
            if base['broadcast']:
                self.add_log('A player counteroffer is pending.')
            return
        require(action=='player_trade_accept','Invalid player trade response.')
        proposer=offer['proposer']; receiver=idx
        require(all(self.players[proposer].resources[r]>=n for r,n in offer['give'].items()),'The offeror no longer has the offered resources.')
        require(all(self.players[receiver].resources[r]>=n for r,n in offer['receive'].items()),'You do not have enough resources to accept this offer.')
        for resource in RESOURCE_TYPES:
            offered=offer['give'].get(resource,0); requested=offer['receive'].get(resource,0)
            self.players[proposer].resources[resource]-=offered
            self.players[receiver].resources[resource]-=requested
            self.players[proposer].gain(resource,requested)
            self.players[receiver].gain(resource,offered)
        self.trade_offer=None; self.trade_counters={}
        if offer['broadcast']:
            self.add_log(f'{self.players[proposer].species} and {self.players[receiver].species} completed a public player trade.')

    def action(self,idx,action,data):
        def require(condition,msg):
            if not condition: raise ValueError(msg)
        if action=='player_trade_preference':
            require(self.player_trading and type(idx) is int and 0<=idx<len(self.players) and not self.players[idx].is_ai_slot,'Player trading is unavailable.')
            require(type(data.get('enabled')) is bool,'Choose whether to enable player trades.')
            self.players[idx].trading_enabled=data['enabled']
            if not data['enabled']: self.expire_ineligible_trades()
            return
        if action=='dismiss_nuke_report':
            require(type(idx) is int and 0<=idx<len(self.players) and not self.players[idx].is_ai_slot,'Invalid player.')
            report_id=data.get('id')
            require(type(report_id) is int and any(report['id']==report_id for report in self.nuke_reports[idx]),'Nuclear report is no longer available.')
            self.nuke_reports[idx]=[report for report in self.nuke_reports[idx] if report['id']!=report_id]
            return
        require(not self.game_over,'Match is over.')
        if self.setup is not None:
            self.setup_action(idx,action,data); return
        if self.round_roll is not None:
            self.round_roll_action(idx,action); return
        if self.battle_context and self.battle_context['stage'] in ('round','summary'):
            require(action in ('battle_ready','battle_hospital','battle_close'),'A battle response is pending.')
            self.battle_action(idx,action,data); self.check_winner(); return
        if self.events:
            require(action=='react' and idx==self.events[-1]['idx'] and not self.players[idx].is_ai_slot,'A reaction is pending.')
            self.resolve_event(idx,data); self.check_winner(); return
        if action in ('player_trade_offer','player_trade_accept','player_trade_counter','player_trade_reject','player_trade_cancel'):
            require(type(idx) is int and 0<=idx<len(self.players) and not self.players[idx].is_ai_slot,'AI factions cannot be controlled by a player.')
            self.trade_action(idx,action,data); self.check_winner(); return
        require(idx==self.current_player_index and not self.current_player.is_ai_slot,'It is not your turn.')
        p=self.current_player
        if self.pending_dice is not None:
            require(action=='resolve_wild','Resolve the Wild dice first.')
            choices=data.get('choices'); dice=self.pending_dice
            require(isinstance(choices,list) and len(choices)==dice.count('Wild') and all(x in RESOURCE_TYPES for x in choices),'Choose one resource for each Wild die.')
            require(dice.count('Wild')!=2 or choices[0]==choices[1],'Double Wild must produce the same resource twice.')
            it=iter(choices); self.finish_production(dice,[next(it) if x=='Wild' else x for x in dice]); self.check_winner(); return
        require(action in ACTION_PHASES and self.phase in ACTION_PHASES[action] or action=='exchange_spy' and self.phase in ('Actions','Discard'),'Action unavailable in this phase.')
        if action=='redistribute':
            require(self.redistrib(idx,self.region(data.get('source')),self.region(data.get('target')),data.get('count')),'Redistribution is only available before other actions in controlled territory.'); return
        if self.blackmail is not None:
            require(action=='play_spy' and data.get('card')=='Blackmail','Finish the revealed Blackmail card first.')
        if action=='blackmail_reveal':
            v=data.get('victim'); require(type(v) is int and v in self.eligible_victims(idx) and self.spy_ready(idx,'Blackmail'),'Invalid Blackmail target.')
            self.blackmail=(idx,v); return
        if action=='prepare':
            before=self.total_herds(idx); buildings=self.building_count(idx)
            self.perform_preparation(idx); recruited=self.total_herds(idx)-before
            recruited_text=f'{recruited} herd'+('' if recruited==1 else 's')
            self.phase='Actions'; self.status=f'Preparation complete: {recruited_text} recruited. Choose an action.'
            if recruited<buildings: self.status+=' Herd supply cap prevented additional recruitment.'
        elif action=='roll_resources':
            if p.has_mutation('Lucky'):
                dice=data.get('choices'); require(isinstance(dice,list) and len(dice)==2 and all(x in RESOURCE_TYPES for x in dice),'Choose both Lucky resources.')
            else: dice=random.choices(RESOURCE_DIE_FACES,k=2)
            if 'Wild' in dice: self.pending_dice=dice; self.status='Choose the Wild resource results.'
            else: self.finish_production(dice,dice)
        elif action=='end_turn':
            discard=data.get('discards',[]); need=max(0,p.total_resources()-HAND_LIMIT)
            require(isinstance(discard,list) and len(discard)==need and all(x in RESOURCE_TYPES for x in discard),'Discard down to seven resources.')
            require(all(discard.count(r)<=p.resources[r] for r in RESOURCE_TYPES),'Not enough resources to discard.')
            for r in discard: p.resources[r]-=1
            self.advance_turn(); return
        elif action=='move':
            source=self.region(data.get('source')); target=self.region(data.get('target')); count=data.get('count')
            require(type(count) is int and 1<=count<=sum(self.ready_herds(source,idx)),'Choose a herd count within the unused herds remaining at this source.')
            require(self.move_or_attack(idx,source,target,count),'Invalid movement target or herd count.'); self.status=self.status if self.events else self.last_roll_text
        elif action=='start_battle':
            target=self.region(data.get('target')); allocations=data.get('forces')
            require(isinstance(allocations,list) and allocations,'Choose at least one attacking herd.')
            require(target in self.regions,'Invalid battle target.')
            owner=target.controlling_player()
            defended=(owner is not None and target.total_herds(owner)>0) or target.human_token is not None
            undefended_building=owner is not None and owner!=idx and not defended and (target.barn_owner==owner or target.armory_owner==owner)
            require(owner!=idx and (defended or undefended_building),'Choose a property with defending herds or humans, or an undefended enemy building.')
            planned=[]
            seen=set()
            for item in allocations:
                require(isinstance(item,dict),'Invalid attacking force.')
                source=self.region(item.get('source')); count=item.get('count')
                require(source not in seen,'Each source property may be selected once.')
                seen.add(source)
                require(source in self.neighbors(target) and source.controlling_player()==idx,'Attacking herds must come from an adjacent friendly property.')
                h,n=self.ready_herds(source,idx)
                require(type(count) is int and 1<=count<=h+n,'Choose a valid number of unused herds from each source.')
                planned.append((source,count,min(count,h),max(0,count-h)))
            require(planned,'Choose at least one attacking herd.')
            for source,count,moving_h,moving_n in planned:
                self.ready[source]=[self.ready[source][0]-moving_h,self.ready[source][1]-moving_n]
                source.healthy_herds[idx]=source.healthy_herds.get(idx,0)-moving_h
                source.injured_herds[idx]=source.injured_herds.get(idx,0)-moving_n
                source.cleanup()
                target.add_herds(idx,moving_h,True); target.add_herds(idx,moving_n,False); target.cleanup()
            target.attacked_this_turn=True
            self.turn_attacked_regions.add(target)
            if undefended_building:
                if target.barn_owner==owner: target.barn_owner=None
                if target.armory_owner==owner: target.armory_owner=None
                reward=self.mark_conquest(target)
                self.status=f'{p.species} occupied an undefended property. {reward}'
                self.add_log(self.status)
            else:
                origin=planned[0][0]
                self.resolve_combat(idx,target,owner,origin,[(source,h,n) for source,_,h,n in planned])
        elif action in ('heal','build_barn','build_armory','launch_nuke'):
            r=self.region(data.get('region'))
            if action=='heal':
                h,n=self.ready.get(r,[0,0]); require(n>0 and r.heal_herd(idx),'No unused injured herd here.'); self.ready[r]=[h,n-1]; self.status='One herd healed.'
            elif action=='build_barn':
                require(r.controlling_player()==idx and r.barn_owner is None and r.armory_owner is None and self.barn_count(idx)<MAX_BARNS_PER_PLAYER and p.can_afford(BARN_COST),'Barn requirements not met.')
                require(p.pay(BARN_COST,data.get('payment')),'Invalid payment.'); r.barn_owner=idx; self.status='Barn constructed.'
            elif action=='build_armory':
                require(r.barn_owner==idx and self.armory_count(idx)<MAX_ARMORIES_PER_PLAYER and p.can_afford(ARMORY_COST),'Armory requirements not met.')
                require(p.pay(ARMORY_COST,data.get('payment')),'Invalid payment.'); r.barn_owner=None; r.armory_owner=idx; self.status='Armory constructed.'
            else:
                require(p.nuke_tokens_unspent>0 and any(n.controlling_player()==idx for n in self.neighbors(r)),'Nuke must target a region adjacent to your territory.')
                p.nuke_tokens_unspent-=1; self.apply_nuke_damage(r,idx); self.status='Nuke launched.'
        elif action=='buy_spy':
            require(self.buy_spy(idx,data.get('payment')),'Cannot buy a Spy or invalid payment.'); self.status='Spy card purchased.'
        elif action=='build_nuke':
            require(self.nuke_supply()>0 and p.pay(NUKE_COST,data.get('payment')),'Cannot afford a Nuke, invalid payment or supply exhausted.'); p.nuke_tokens_total+=1; p.nuke_tokens_unspent+=1; self.status='Nuke constructed.'
        elif action=='trade':
            give=data.get('give'); receive=data.get('receive'); rate=2 if p.has_mutation('Hyper-Intelligent') else TRADE_RATE
            require(give in RESOURCE_TYPES and receive in RESOURCE_TYPES and give!=receive and p.resources[give]>=rate,'Invalid trade.')
            p.resources[give]-=rate; p.gain(receive); self.status=f'Traded {rate} {give} for {receive}.'
        elif action=='play_spy':
            card=data.get('card'); require(card in p.spy_cards,'Card not in your hand.'); kw={}
            if card=='Pocket Nuke': kw['target_region']=self.region(data.get('region'))
            if card=='Propaganda': require(data.get('resource') in RESOURCE_TYPES,'Choose a resource.'); kw['resource']=data['resource']
            if card=='Thievery':
                require(data.get('resource') in RESOURCE_TYPES,'Choose one resource type.'); kw['resource']=data['resource']
            if card=='Blackmail':
                v=data.get('victim'); require(type(v) is int and self.blackmail==(idx,v),'Reveal a higher-VP rival first.'); kw['victim']=v; kw['choices']=data.get('choices'); require(isinstance(kw['choices'],list),'Select the resources to steal.')
            require(self.play_spy_card(card,idx,**kw),'No eligible target.'); self.status=f'Played {card}.'
        elif action=='exchange_spy': require(self.exchange_spy(idx,data.get('card')),'Exchange unavailable.')
        if action!='prepare': self.flying_open=False
        self.check_winner()

    def snapshot(self,viewer):
        players=[]
        for i,p in enumerate(self.players):
            vp_breakdown=dict(barns=self.barn_count(i),armories=self.armory_count(i),conquest_tokens=p.vp_tokens,nukiest_award=int(self.nukiest_owner==i))
            mutation=p.mutation[:] if isinstance(p.mutation,list) else p.mutation
            players.append(dict(species=p.species,color=p.color,name=p.player_name if not p.is_ai_slot else 'AI',ai=p.is_ai_slot,trading_enabled=p.trading_enabled,mutation=mutation,vp=self.visible_vp(i),vp_breakdown=vp_breakdown,herds=self.total_herds(i),buildings=self.building_count(i),resource_count=p.total_resources(),spy_count=len(p.spy_cards),spy_score=self.spy_score(i),ready_spies=[c for c in dict.fromkeys(p.spy_cards) if self.spy_ready(i,c)] if i==viewer else None,nukes=p.nuke_tokens_unspent,nukes_used=p.nuke_tokens_total-p.nuke_tokens_unspent,nuke_total=p.nuke_tokens_total,resources=p.resources.copy() if i==viewer else None,spies=p.spy_cards[:] if i==viewer else None))
        regions=[dict(id=f'{r.q},{r.r}',q=r.q,r=r.r,terrain=r.region_type,resource=r.resource,owner=r.controlling_player(),home=r.starting_player,contested=r.battle_active,allied_humans=bool(r.human_token and r.controlling_player() is not None and self.players[r.controlling_player()].has_mutation('Adorable')),humans=(r.human_token if r.human_revealed or (viewer is not None and r.controlling_player()==viewer and self.players[viewer].has_mutation('Adorable')) else '?') if r.human_token is not None else None,healthy=r.healthy_herds.copy(),injured=r.injured_herds.copy(),barn=r.barn_owner,armory=r.armory_owner,turmoil=r.turmoil,attacked=r.attacked_this_turn,ready=sum(self.ready_herds(r,viewer)) if viewer==self.current_player_index else 0,ready_injured=self.ready_herds(r,viewer)[1] if viewer==self.current_player_index else 0,nuked=r in self.nuked_regions) for r in self.regions]
        event=None
        if self.events:
            e=self.events[-1]; event={'kind':e['kind'],'idx':e['idx']}
            if viewer==e['idx']:
                event.update(region=f"{e['region'].q},{e['region'].r}" if 'region' in e else None,attacker=e.get('attacker'),pocket=e.get('pocket',False),targets=[f'{r.q},{r.r}' for r in self.event_options(e)],hack=self.spy_ready(viewer,'Hacking'),pocket_ready=self.spy_ready(viewer,'Pocket Nuke'))
                if e['kind']=='battle_damage': event.update(damage=e['damage'],options=e['options'])
        blackmail=None
        if self.blackmail and self.blackmail[0]==viewer:
            v=self.blackmail[1]; blackmail={'victim':v,'resources':self.players[v].resources.copy()}
        battle_flow=None
        if self.battle_context is not None:
            c=self.battle_context; participants=[c['attacker']]+([c['defender']] if c['defender'] is not None else [])
            battle_flow=dict(stage=c['stage'],attacker=c['attacker'],defender=c['defender'],
                region=f'{c["region"].q},{c["region"].r}',round=c['round'],
                ready={str(i):i in c['ready'] for i in participants},
                properties=self.battle_property_snapshots(c),
                origins=[f'{r.q},{r.r}' for r,_,_ in c['origins']],
                response_mode=self.battle_wait_mode,seconds_remaining=max(0,int(c['deadline']-time.monotonic())) if c['deadline'] else None)
            pending=c.get('pending_exchange')
            if pending:
                battle_flow.update(attacker_rolls=pending['attacker_rolls'],defender_rolls=pending['defender_rolls'],
                    attack_damage=pending['attack_damage'],defense_damage=pending['defense_damage'],farmer_hits=pending['farmer_hits'],
                    attacker_bonus=pending['attacker_bonus'],defender_bonus=pending['defender_bonus'])
            if viewer in participants:
                battle_flow['my_ready']=viewer in c['ready']
                battle_flow['retreat_targets']=[f'{r.q},{r.r}' for r in self.battle_retreat_targets(c,viewer)] if c['stage']=='round' and c['region'].total_herds(viewer) else []
                battle_flow['can_retreat']=bool(battle_flow['retreat_targets'])
                battle_flow['can_hospital']=self.can_play_battle_hospital(viewer) if c['stage'] in ('round','summary') else False
                battle_flow['my_role']='attacker' if viewer==c['attacker'] else 'defender'
        if self.battle_context is not None:
            exchanges=self.battle_context['exchanges']
            battle=dict(exchanges[-1]) if exchanges else None
            if battle is not None: battle['exchanges']=[{key:value for key,value in exchange.items() if key!='exchanges'} for exchange in exchanges]
        else:
            battle=self.battle_reports.get(viewer) if viewer is not None else self.last_battle
        roll_notice=None
        if self.roll_notice is not None:
            roll_notice=dict(self.roll_notice,dice=self.roll_notice['dice'][:],resolved=self.roll_notice['resolved'][:],
                             players=[dict(p,gains=p['gains'].copy(),lucky_bonus=p['lucky_bonus'].copy()) for p in self.roll_notice['players']])
        wild_benefits=self.resource_production_counts(viewer) if viewer==self.current_player_index and self.pending_dice is not None else None
        trade_offers=[]
        if self.trade_offer is not None:
            for offer in [self.trade_offer,*self.trade_counters.values()]:
                visible=(viewer is None or self.players[viewer].trading_enabled) and (offer['broadcast'] or viewer in (offer['proposer'],offer['target']) and viewer is not None)
                if not visible: continue
                responder=self.trade_can_respond(viewer,offer)
                trade_offers.append(dict(id=offer['id'],proposer=offer['proposer'],proposer_name=self.players[offer['proposer']].species,
                    target=offer['target'],target_name=self.players[offer['target']].species if offer['target'] is not None else None,
                    broadcast=offer['broadcast'],counter=offer['counter'],give=offer['give'].copy(),receive=offer['receive'].copy(),
                    declined=viewer in offer.get('declined',set()),can_respond=responder,can_cancel=viewer==offer['proposer'],
                    can_accept=responder and all(self.players[offer['proposer']].resources[r]>=n for r,n in offer['give'].items())
                        and all(self.players[viewer].resources[r]>=n for r,n in offer['receive'].items())))
        trade_pending=self.trade_offer is not None and (bool(trade_offers) or viewer==self.current_player_index)
        trade_offer=trade_offers[0] if trade_offers else None
        return dict(target_vp=self.target_vp,setup=self.setup_snapshot(viewer),map_shape_index=self.map_shape_index,starting_coords=[f'{q},{r}' for q,r in self.starting_coords()],turn_order_mode=self.turn_order_mode,turn_order=self.turn_order[:],turn_order_rolls=self.turn_order_rolls,round_roll=self.round_roll_snapshot(),battle=battle,battle_flow=battle_flow,battle_wait_mode=self.battle_wait_mode,mutation_count=self.mutation_count,allow_duplicate_mutations=self.allow_duplicate_mutations,double_mutation_switch=self.double_mutation_switch,nuke_supply=self.nuke_supply(),nuke_reports=self.nuke_reports[viewer] if viewer is not None else [],event=event,blackmail=blackmail,player_trading=self.player_trading,trade_pending=trade_pending,trade_offer=trade_offer,trade_offers=trade_offers,flying=self.flying_open,players=players,regions=regions,turn=self.turn_number,current=self.current_player_index,phase=self.phase,over=self.game_over,winner=self.winner,nukiest=self.nukiest_owner,roll=self.last_roll_text,roll_notice=roll_notice,roll_game_id=self.roll_game_id,wild_benefits=wild_benefits,log=self.turn_log[-35:],status=self.status,deck_count=len(self.spy_deck),pending=self.pending_dice)
