import pygame
import sys
import random
import numpy as np
import datetime
import config
from world.terrain import (generate_terrain, assign_biomes, biome_color,
                            generate_rivers, generate_ponds)
from world.plant_grid import (create_plant_grid, update_plant_grid,
                               update_shore_microbes, precompute_shore_cells)
from systems.weather import WeatherSystem
from systems.genetics import inherit_genome, check_lineage_apex
from systems.god_mode import GodMode
from data.fossil_record import FossilRecord
from entities.protoceratops import Protoceratops
from entities.velociraptor import Velociraptor
from entities.mosasaur import Mosasaur
from entities.kronosaur import Kronosaur
from entities.abomination import Abomination
from entities.oviraptor import Oviraptor
from entities.egg import Egg
from entities.corpse import Corpse
from ui.renderer import Renderer

def find_largest_lake_center(biomes):
    gh = config.GRID_HEIGHT
    gw = config.GRID_WIDTH
    visited = np.zeros((gh, gw), dtype=bool)
    best_center = (config.WORLD_WIDTH // 2, config.WORLD_HEIGHT // 2)
    best_size = 0

    def flood_fill(start_y, start_x):
        cells = []
        stack = [(start_y, start_x)]
        while stack:
            y, x = stack.pop()
            if y < 0 or y >= gh or x < 0 or x >= gw:
                continue
            if visited[y, x] or biomes[y, x] not in (
                    "riverbank", "river", "pond"):
                continue
            visited[y, x] = True
            cells.append((y, x))
            stack.extend([(y+1,x),(y-1,x),(y,x+1),(y,x-1)])
        return cells

    for y in range(0, gh, 4):
        for x in range(0, gw, 4):
            if not visited[y, x] and biomes[y, x] == "riverbank":
                cells = flood_fill(y, x)
                if len(cells) > best_size:
                    best_size = len(cells)
                    avg_y = sum(c[0] for c in cells) / len(cells)
                    avg_x = sum(c[1] for c in cells) / len(cells)
                    best_center = (
                        int(avg_x * config.TILE_SIZE),
                        int(avg_y * config.TILE_SIZE)
                    )

    print(f"Largest lake found: {best_size} cells, center at {best_center}")
    return best_center

def build_world_surface(biomes, elevation, moisture):
    gw = config.GRID_WIDTH
    gh = config.GRID_HEIGHT
    ts = config.TILE_SIZE
    surface = pygame.Surface((config.WORLD_WIDTH, config.WORLD_HEIGHT))
    for y in range(gh):
        for x in range(gw):
            base  = biome_color(biomes[y, x], elevation[y, x], moisture[y, x])
            shade = (elevation[y, x] - 0.5) * 80
            color = tuple(max(0, min(255, int(c + shade))) for c in base)
            pygame.draw.rect(surface, color, (x * ts, y * ts, ts, ts))
    return surface

def spawn_protoceratops(biomes, lake_x, lake_y,
                         pond_centers, count=80, radius=2000):
    creatures = []
    attempts  = 0
    while len(creatures) < count and attempts < 50000:
        attempts += 1
        if pond_centers and random.random() < 0.3:
            px, py = random.choice(pond_centers)
            wx = max(0, min(config.WORLD_WIDTH  - 1,
                            px + random.randint(-300, 300)))
            wy = max(0, min(config.WORLD_HEIGHT - 1,
                            py + random.randint(-300, 300)))
        else:
            wx = random.randint(max(0, lake_x - radius),
                                min(config.WORLD_WIDTH  - 1, lake_x + radius))
            wy = random.randint(max(0, lake_y - radius),
                                min(config.WORLD_HEIGHT - 1, lake_y + radius))
        gx = int(wx // config.TILE_SIZE)
        gy = int(wy // config.TILE_SIZE)
        if biomes[gy, gx] in ("fern_plains", "jungle"):
            p = Protoceratops(wx, wy)
            p.lineage_id = len(creatures) // 3
            creatures.append(p)
    attempts = 0
    while len(creatures) < count and attempts < 50000:
        attempts += 1
        wx = random.randint(0, config.WORLD_WIDTH  - 1)
        wy = random.randint(0, config.WORLD_HEIGHT - 1)
        gx = int(wx // config.TILE_SIZE)
        gy = int(wy // config.TILE_SIZE)
        if biomes[gy, gx] in ("fern_plains", "jungle"):
            p = Protoceratops(wx, wy)
            p.lineage_id = len(creatures) // 3
            creatures.append(p)
    return creatures

def spawn_raptors(biomes, lake_x, lake_y,
                  pond_centers, count=6, radius=1200):
    raptors  = []
    attempts = 0
    while len(raptors) < count and attempts < 20000:
        attempts += 1
        if pond_centers and random.random() < 0.4:
            px, py = random.choice(pond_centers)
            wx = max(0, min(config.WORLD_WIDTH  - 1,
                            px + random.randint(-400, 400)))
            wy = max(0, min(config.WORLD_HEIGHT - 1,
                            py + random.randint(-400, 400)))
        else:
            wx = random.randint(max(0, lake_x - radius),
                                min(config.WORLD_WIDTH  - 1, lake_x + radius))
            wy = random.randint(max(0, lake_y - radius),
                                min(config.WORLD_HEIGHT - 1, lake_y + radius))
        gx = int(wx // config.TILE_SIZE)
        gy = int(wy // config.TILE_SIZE)
        if biomes[gy, gx] in ("fern_plains", "jungle", "coastal"):
            r = Velociraptor(wx, wy)
            r.home_x = float(wx)
            r.home_y = float(wy)
            raptors.append(r)
    attempts = 0
    while len(raptors) < count and attempts < 20000:
        attempts += 1
        wx = random.randint(0, config.WORLD_WIDTH  - 1)
        wy = random.randint(0, config.WORLD_HEIGHT - 1)
        gx = int(wx // config.TILE_SIZE)
        gy = int(wy // config.TILE_SIZE)
        if biomes[gy, gx] in ("fern_plains", "jungle"):
            raptors.append(Velociraptor(wx, wy))
    return raptors

def spawn_mosasaurs(biomes, lake_x, lake_y,
                    pond_centers, count=2, radius=400):
    mosasaurs    = []
    water_biomes = {"riverbank", "pond"}
    locations    = [(lake_x, lake_y, radius)]
    if pond_centers:
        for px, py in pond_centers[:3]:
            locations.append((px, py, 200))

    for lx, ly, lr in locations:
        if len(mosasaurs) >= count:
            break
        loc_attempts = 0
        while loc_attempts < 2000:
            loc_attempts += 1
            wx = random.randint(max(0, lx - lr),
                                min(config.WORLD_WIDTH  - 1, lx + lr))
            wy = random.randint(max(0, ly - lr),
                                min(config.WORLD_HEIGHT - 1, ly + lr))
            gx = int(wx // config.TILE_SIZE)
            gy = int(wy // config.TILE_SIZE)
            if biomes[gy, gx] in water_biomes:
                mosasaurs.append(Mosasaur(wx, wy))
                break
    return mosasaurs

def spawn_oviraptors(biomes, lake_x, lake_y,
                     pond_centers, count=12, radius=2000):
    oviraptors = []
    attempts   = 0
    while len(oviraptors) < count and attempts < 20000:
        attempts += 1
        if pond_centers and random.random() < 0.5:
            px, py = random.choice(pond_centers)
            wx = max(0, min(config.WORLD_WIDTH  - 1,
                            px + random.randint(-500, 500)))
            wy = max(0, min(config.WORLD_HEIGHT - 1,
                            py + random.randint(-500, 500)))
        else:
            wx = random.randint(max(0, lake_x - radius),
                                min(config.WORLD_WIDTH  - 1, lake_x + radius))
            wy = random.randint(max(0, lake_y - radius),
                                min(config.WORLD_HEIGHT - 1, lake_y + radius))
        gx = int(wx // config.TILE_SIZE)
        gy = int(wy // config.TILE_SIZE)
        if biomes[gy, gx] in ("fern_plains", "jungle", "coastal"):
            oviraptors.append(Oviraptor(wx, wy))
    return oviraptors

def get_all_entities(creatures, raptors, oviraptors,
                     mosasaurs, kronosaurs, abominations):
    """Return all selectable entities in one list."""
    return (creatures + raptors + oviraptors +
            mosasaurs + kronosaurs + abominations)

def find_clicked_entity(screen_x, screen_y, cam_x, cam_y, zoom,
                         creatures, raptors, oviraptors,
                         mosasaurs, kronosaurs, abominations):
    """Return the nearest entity to a screen click or None."""
    all_ents = get_all_entities(
        creatures, raptors, oviraptors,
        mosasaurs, kronosaurs, abominations)
    best      = None
    best_dist = 20 / zoom  # click tolerance in world pixels

    for ent in all_ents:
        if not ent.alive:
            continue
        ex = int((ent.x - cam_x) * zoom)
        ey = int((ent.y - cam_y) * zoom)
        dist = math.sqrt((screen_x - ex)**2 + (screen_y - ey)**2)
        if dist < best_dist:
            best_dist = dist
            best      = ent
    return best

import math

def main():
    pygame.init()
    screen = pygame.display.set_mode((config.WINDOW_WIDTH, config.WINDOW_HEIGHT))
    pygame.display.set_caption(config.TITLE)
    clock  = pygame.time.Clock()
    font   = pygame.font.SysFont("monospace", 14)
    small_font = pygame.font.SysFont("monospace", 11)
    renderer = Renderer(screen, font)

    # Systems
    god_mode = GodMode()
    god_mode.init_font()

    run_id      = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    fossil      = FossilRecord(run_id)

    print("Generating terrain...")
    elevation, moisture = generate_terrain()
    biomes = assign_biomes(elevation, moisture)

    print("Generating rivers...")
    biomes, rivers = generate_rivers(elevation, biomes)

    print("Finding largest lake...")
    lake_x, lake_y = find_largest_lake_center(biomes)

    print("Generating ponds...")
    biomes, pond_centers = generate_ponds(elevation, moisture, biomes,
                                          lake_x, lake_y)

    print("Building world surface...")
    world_surface = build_world_surface(biomes, elevation, moisture)

    print("Growing plants...")
    plant_density, plant_nutrients = create_plant_grid(biomes)

    print("Precomputing shore cells...")
    shore_cells = precompute_shore_cells(biomes)
    print(f"Shore cells: {len(shore_cells)}")

    print("Spawning creatures...")
    creatures  = spawn_protoceratops(biomes, lake_x, lake_y,
                                     pond_centers, count=80)
    raptors    = spawn_raptors(biomes, lake_x, lake_y,
                               pond_centers, count=config.RAPTOR_COUNT)
    mosasaurs  = spawn_mosasaurs(biomes, lake_x, lake_y,
                                 pond_centers, count=config.MOSASAUR_COUNT)
    oviraptors = spawn_oviraptors(biomes, lake_x, lake_y,
                                  pond_centers, count=config.OVIRAPTOR_COUNT)
    kronosaurs   = []
    abominations = []
    eggs         = []
    corpses      = []

    weather = WeatherSystem()

    print(f"World ready. {len(creatures)} Protoceratops, "
          f"{len(raptors)} Raptors, {len(mosasaurs)} Mosasaurs, "
          f"{len(oviraptors)} Oviraptors.")
    print(f"Pond anchors: {len(pond_centers)}")
    print(f"Run ID: {run_id}")

    fossil.log_event(0, weather.season, "run_start",
                     f"Blue_Sky run started. "
                     f"{len(creatures)} Proto, {len(raptors)} Raptors, "
                     f"{len(oviraptors)} Oviraptors.")

    cam_x = max(0, lake_x - config.WINDOW_WIDTH  // 2)
    cam_y = max(0, lake_y - config.WINDOW_HEIGHT // 2)
    zoom  = 1.0

    # Sim speed
    sim_speed       = 1.0
    paused          = False
    speed_labels    = {1.0: "1x", 2.0: "2x", 4.0: "4x", 8.0: "8x"}

    plant_tick          = 0
    microbe_tick        = 0
    frame               = 0
    last_apex_check_day = -1
    last_snapshot_day   = -1
    last_lineage_day    = -1
    kronosaur_spawned   = False
    abomination_spawned = False

    # Inspector
    selected_entity = None

    running = True
    while running:
        raw_dt = clock.tick(config.FPS)
        frame += 1

        # Apply sim speed
        dt = 0 if paused else int(raw_dt * sim_speed)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                    print(f"  {'PAUSED' if paused else 'RESUMED'}")
                elif event.key == pygame.K_1:
                    sim_speed = 1.0
                elif event.key == pygame.K_2:
                    sim_speed = 2.0
                elif event.key == pygame.K_3:
                    sim_speed = 4.0
                elif event.key == pygame.K_4:
                    sim_speed = 8.0
                elif event.key == pygame.K_g:
                    god_mode.toggle()
                    selected_entity = None

            if event.type == pygame.MOUSEWHEEL:
                zoom += event.y * config.ZOOM_STEP
                zoom = max(config.ZOOM_MIN, min(config.ZOOM_MAX, zoom))

            if event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = event.pos
                if god_mode.active:
                    god_mode.handle_click(
                        mx, my, event.button,
                        cam_x, cam_y, zoom,
                        creatures, raptors, biomes,
                        plant_density, plant_nutrients, weather)
                else:
                    if event.button == 1:
                        clicked = find_clicked_entity(
                            mx, my, cam_x, cam_y, zoom,
                            creatures, raptors, oviraptors,
                            mosasaurs, kronosaurs, abominations)
                        selected_entity = clicked

        if not paused:
            keys = pygame.key.get_pressed()
            spd  = config.CAMERA_SPEED
            if keys[pygame.K_LEFT]  or keys[pygame.K_a]: cam_x -= spd
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]: cam_x += spd
            if keys[pygame.K_UP]    or keys[pygame.K_w]: cam_y -= spd
            if keys[pygame.K_DOWN]  or keys[pygame.K_s]: cam_y += spd

        max_cam_x = config.WORLD_WIDTH  - int(config.WINDOW_WIDTH  / zoom)
        max_cam_y = config.WORLD_HEIGHT - int(config.WINDOW_HEIGHT / zoom)
        cam_x = max(0, min(cam_x, max_cam_x))
        cam_y = max(0, min(cam_y, max_cam_y))

        if dt > 0:
            # Systems
            weather.update(dt)
            god_mode.update(dt)

            plant_tick += 1
            if plant_tick >= 10:
                plant_tick = 0
                update_plant_grid(plant_density, plant_nutrients,
                                  weather.plant_growth_mult)

            microbe_tick += 1
            if microbe_tick >= config.MICROBE_UPDATE_INTERVAL:
                microbe_tick = 0
                update_shore_microbes(plant_nutrients, shore_cells)

            if frame % 30 == 0:
                renderer.record_populations(creatures, raptors)

            current_day = weather.sim_day

            # Population snapshot every 5 days
            if current_day > 0 and current_day % 5 == 0 and \
                    current_day != last_snapshot_day:
                last_snapshot_day = current_day
                fossil.snapshot_population(
                    current_day, weather.season,
                    creatures, raptors, oviraptors, eggs, corpses)
                fossil.update_lineages(current_day, creatures)

            # Lineage update every 10 days
            if current_day > 0 and current_day % 10 == 0 and \
                    current_day != last_lineage_day:
                last_lineage_day = current_day
                fossil.flush_lineages(current_day)

            # Apex lineage check every 5 sim days
            if (current_day > 0 and
                    current_day % 5 == 0 and
                    current_day != last_apex_check_day):
                last_apex_check_day = current_day
                apex_lineages = check_lineage_apex(
                    creatures, config.APEX_PROTO_GENE_THRESHOLD)
                for c in creatures:
                    if c.lineage_id in apex_lineages and not c.is_apex:
                        c.is_apex = True
                        msg = (f"APEX PROTO lineage {c.lineage_id} emerged! "
                               f"Gen {c.generation}, Age {c.age:.1f}")
                        print(f"  *** {msg} ***")
                        fossil.log_event(current_day, weather.season,
                                         "apex_proto", msg)

            # Kronosaur spawn
            if not kronosaur_spawned and len(mosasaurs) >= 2:
                if all(m.is_apex for m in mosasaurs):
                    kronosaur_spawned = True
                    k = Kronosaur(lake_x, lake_y)
                    kronosaurs.append(k)
                    msg = "THE KRONOSAUR RISES. The lake belongs to it now."
                    print(f"  *** {msg} ***")
                    fossil.log_event(current_day, weather.season,
                                     "kronosaur_rise", msg)

            # Abomination spawn
            proto_count = len(creatures)
            if (not abomination_spawned and
                    proto_count >= config.ABOMINATION_SPAWN_THRESHOLD):
                abomination_spawned = True
                spawn_side = random.randint(0, 3)
                if spawn_side == 0:
                    ax, ay = random.randint(0, config.WORLD_WIDTH), 0
                elif spawn_side == 1:
                    ax, ay = (config.WORLD_WIDTH,
                              random.randint(0, config.WORLD_HEIGHT))
                elif spawn_side == 2:
                    ax, ay = (random.randint(0, config.WORLD_WIDTH),
                              config.WORLD_HEIGHT)
                else:
                    ax, ay = 0, random.randint(0, config.WORLD_HEIGHT)
                abominations.append(Abomination(ax, ay))
                msg = (f"THE ABOMINATION WALKS. "
                       f"Population: {proto_count}.")
                print(f"  *** {msg} ***")
                fossil.log_event(current_day, weather.season,
                                 "abomination_walk", msg)

            if (abomination_spawned and
                    len(abominations) == 0 and
                    proto_count >= config.ABOMINATION_SPAWN_THRESHOLD):
                ax, ay = 0, random.randint(0, config.WORLD_HEIGHT)
                abominations.append(Abomination(ax, ay))
                msg = "THE ABOMINATION RETURNS."
                print(f"  *** {msg} ***")
                fossil.log_event(current_day, weather.season,
                                 "abomination_return", msg)

            # ── UPDATE CREATURES ─────────────────────────────────
            new_eggs    = []
            new_corpses = []

            # Protoceratops
            alive_creatures = []
            for c in creatures:
                c.update(dt, plant_density, plant_nutrients,
                         weather, biomes, creatures, weather)
                if c.alive:
                    alive_creatures.append(c)
                    if c.pending_egg:
                        c.pending_egg = False
                        count = c.pending_egg_count
                        for _ in range(count):
                            genome = inherit_genome(
                                c.genome,
                                c._mate_target.genome
                                if c._mate_target else c.genome)
                            new_eggs.append(
                                Egg(c.x, c.y, genome,
                                    c.lineage_id, c.generation + 1))
                        print(f"  Egg laid x{count}! "
                              f"Lineage {c.lineage_id}, "
                              f"Gen {c.generation + 1}")
                else:
                    fossil.check_notable_creature(c, current_day)
                    new_corpses.append(
                        Corpse(c.x, c.y,
                               nutrition=config.CORPSE_NUTRITION))
                    print(f"  Protoceratops died. Age: {c.age:.1f} days.")
            creatures = alive_creatures

            # Raptors
            alive_raptors = []
            new_raptors   = []
            for r in raptors:
                r.update(dt, plant_density, plant_nutrients, weather, biomes,
                         creatures + raptors, corpses, weather)
                if r.alive:
                    alive_raptors.append(r)
                    if r.pending_pup:
                        r.pending_pup = False
                        pup = Velociraptor(r.x, r.y, genome=r._pup_genome)
                        pup.lineage_id  = r._pup_lineage
                        pup.generation  = r._pup_generation
                        pup.hunger      = 0.9
                        pup.thirst      = 0.9
                        pup.home_x      = r.x
                        pup.home_y      = r.y
                        if getattr(r, '_pup_is_legendary', False):
                            pup.kill_count = \
                                config.APEX_RAPTOR_OFFSPRING_KILL_HEAD_START
                        new_raptors.append(pup)
                        if r.is_apex or getattr(r, '_pup_is_legendary', False):
                            fossil.log_event(
                                current_day, weather.season,
                                "raptor_pup",
                                f"{'LEGENDARY ' if getattr(r, '_pup_is_legendary', False) else ''}"
                                f"Raptor pup born. "
                                f"Lineage {r._pup_lineage}, "
                                f"Gen {r._pup_generation}")
                else:
                    fossil.check_notable_creature(r, current_day)
                    new_corpses.append(Corpse(r.x, r.y, nutrition=0.3))
            raptors = alive_raptors + new_raptors

            # Oviraptors
            alive_oviraptors = []
            new_ovi_eggs     = []
            for o in oviraptors:
                o.update(dt, plant_density, plant_nutrients, weather, biomes,
                         oviraptors, eggs + new_eggs, corpses, weather)
                if o.alive:
                    alive_oviraptors.append(o)
                    if o.pending_egg:
                        o.pending_egg = False
                        genome = inherit_genome(o.genome, o.genome)
                        new_ovi_eggs.append(
                            Egg(o.x, o.y, genome, 99, o.generation + 1))
                else:
                    fossil.check_notable_creature(o, current_day)
                    new_corpses.append(Corpse(o.x, o.y, nutrition=0.2))
                    print(f"  Oviraptor died. "
                          f"Eggs stolen: {o.kill_count}")
            oviraptors = alive_oviraptors

            # Mosasaurs
            for m in mosasaurs:
                m.update(dt, biomes, creatures + raptors, corpses)
                if m.is_apex and not getattr(m, '_apex_logged', False):
                    m._apex_logged = True
                    fossil.log_event(
                        current_day, weather.season,
                        "apex_mosasaur",
                        f"Mosasaur went APEX after "
                        f"{m.kill_count} kills.")

            # Kronosaurs
            for k in kronosaurs:
                k.update(dt, biomes, creatures + raptors, lake_x, lake_y)

            # Abominations
            alive_abominations = []
            for a in abominations:
                a.update(dt, biomes, plant_density,
                         creatures + raptors, len(creatures))
                if a.alive:
                    alive_abominations.append(a)
            abominations = alive_abominations

            # Corpses
            active_corpses = []
            for corpse in corpses + new_corpses:
                corpse.update(dt, plant_nutrients, biomes)
                if corpse.alive:
                    active_corpses.append(corpse)
            corpses = active_corpses

            # Eggs
            active_eggs = []
            for egg in eggs + new_eggs + new_ovi_eggs:
                egg.update(dt, weather)
                if egg.hatched:
                    if egg.lineage_id == 99:
                        baby = Oviraptor(egg.x, egg.y, genome=egg.genome)
                        baby.generation = egg.generation
                        oviraptors.append(baby)
                        print(f"  Oviraptor hatched!")
                    else:
                        baby = Protoceratops(egg.x, egg.y, genome=egg.genome)
                        baby.lineage_id = egg.lineage_id
                        baby.generation = egg.generation
                        baby.hunger     = 0.8
                        baby.thirst     = 0.8
                        creatures.append(baby)
                        print(f"  Hatched! Lineage {egg.lineage_id}, "
                              f"Gen {egg.generation}")
                elif egg.alive:
                    active_eggs.append(egg)
            eggs = active_eggs

            # Deselect dead entity
            if selected_entity is not None and not selected_entity.alive:
                selected_entity = None

        # ── RENDER ───────────────────────────────────────────────
        screen.fill((0, 0, 0))
        renderer.draw_world(world_surface, plant_density,
                            weather, cam_x, cam_y, zoom)
        renderer.draw_weather(weather)

        for corpse in corpses:
            corpse.draw(screen, cam_x, cam_y, zoom)
        for egg in eggs:
            egg.draw(screen, cam_x, cam_y, zoom)
        for c in creatures:
            c.draw(screen, cam_x, cam_y, zoom)
        for o in oviraptors:
            o.draw(screen, cam_x, cam_y, zoom)
        for r in raptors:
            r.draw(screen, cam_x, cam_y, zoom)
        for m in mosasaurs:
            m.draw(screen, cam_x, cam_y, zoom)
        for k in kronosaurs:
            k.draw(screen, cam_x, cam_y, zoom)
        for a in abominations:
            a.draw(screen, cam_x, cam_y, zoom)

        # Selected ring
        renderer.draw_selected_ring(screen, selected_entity,
                                    cam_x, cam_y, zoom)

        # God mode visuals
        god_mode.draw(screen, cam_x, cam_y, zoom, small_font)

        # UI
        renderer.draw_hud(weather, creatures, raptors, eggs, corpses)

        if selected_entity is not None:
            renderer.draw_inspector(selected_entity, screen)
        else:
            renderer.draw_side_panel(weather, creatures, raptors, eggs,
                                     corpses, oviraptors)

        # Speed indicator in HUD
        speed_str = "PAUSED" if paused else f"{speed_labels.get(sim_speed, '?')}"
        speed_color = (220, 80, 80) if paused else (180, 220, 160)
        speed_surf = font.render(speed_str, True, speed_color)
        screen.blit(speed_surf, (config.WINDOW_WIDTH - 260, 6))

        renderer.draw_god_mode_hud(screen, god_mode, font)

        pygame.display.flip()

    # Save fossil record on exit
    fossil.flush_lineages(weather.sim_day)
    fossil.log_event(weather.sim_day, weather.season, "run_end",
                     f"Run ended. Day {weather.sim_day}. "
                     f"Proto: {len(creatures)}, "
                     f"Raptors: {len(raptors)}")
    print(f"Fossil record saved to {data.fossil_record.DB_PATH}")

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()