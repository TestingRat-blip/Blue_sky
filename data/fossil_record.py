import sqlite3
import os
import config

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "blue_sky.db")

def init_db():
    """Create all tables if they don't exist."""
    conn = sqlite3.connect(DB_PATH)
    c    = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id      TEXT,
            sim_day     INTEGER,
            season      TEXT,
            event_type  TEXT,
            description TEXT,
            timestamp   DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS population_snapshots (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id          TEXT,
            sim_day         INTEGER,
            season          TEXT,
            protoceratops   INTEGER,
            velociraptors   INTEGER,
            oviraptors      INTEGER,
            eggs            INTEGER,
            corpses         INTEGER
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS lineages (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id          TEXT,
            lineage_id      INTEGER,
            first_seen_day  INTEGER,
            last_seen_day   INTEGER,
            peak_population INTEGER,
            max_generation  INTEGER,
            went_apex       INTEGER DEFAULT 0
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS notable_creatures (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id       TEXT,
            species      TEXT,
            record_type  TEXT,
            value        REAL,
            lineage_id   INTEGER,
            generation   INTEGER,
            sim_day      INTEGER,
            description  TEXT
        )
    """)

    conn.commit()
    conn.close()
    print(f"Fossil record initialized at {DB_PATH}")


class FossilRecord:
    def __init__(self, run_id):
        self.run_id = run_id
        init_db()
        self._lineage_data    = {}   # lineage_id -> {first, peak, max_gen, apex}
        self._record_holders  = {    # track bests across the run
            "oldest_proto":    0,
            "most_kills":      0,
            "most_eggs":       0,
            "longest_raptor":  0,
        }

    def log_event(self, sim_day, season, event_type, description):
        """Log any notable event."""
        conn = sqlite3.connect(DB_PATH)
        c    = conn.cursor()
        c.execute("""
            INSERT INTO events (run_id, sim_day, season, event_type, description)
            VALUES (?, ?, ?, ?, ?)
        """, (self.run_id, sim_day, season, event_type, description))
        conn.commit()
        conn.close()
        print(f"  [FOSSIL] {event_type}: {description}")

    def snapshot_population(self, sim_day, season, creatures,
                             raptors, oviraptors, eggs, corpses):
        """Record population counts every N days."""
        conn = sqlite3.connect(DB_PATH)
        c    = conn.cursor()
        c.execute("""
            INSERT INTO population_snapshots
            (run_id, sim_day, season, protoceratops, velociraptors,
             oviraptors, eggs, corpses)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (self.run_id, sim_day, season,
              len(creatures), len(raptors), len(oviraptors),
              len(eggs), len(corpses)))
        conn.commit()
        conn.close()

    def update_lineages(self, sim_day, creatures):
        """Track lineage stats — call periodically."""
        lineage_counts = {}
        for c in creatures:
            lid = c.lineage_id
            if lid not in lineage_counts:
                lineage_counts[lid] = {"count": 0, "max_gen": 0, "apex": False}
            lineage_counts[lid]["count"] += 1
            lineage_counts[lid]["max_gen"] = max(
                lineage_counts[lid]["max_gen"], c.generation)
            if c.is_apex:
                lineage_counts[lid]["apex"] = True

        for lid, data in lineage_counts.items():
            if lid not in self._lineage_data:
                self._lineage_data[lid] = {
                    "first": sim_day,
                    "peak":  data["count"],
                    "max_gen": data["max_gen"],
                    "apex": data["apex"],
                    "last": sim_day,
                }
            else:
                self._lineage_data[lid]["peak"] = max(
                    self._lineage_data[lid]["peak"], data["count"])
                self._lineage_data[lid]["max_gen"] = max(
                    self._lineage_data[lid]["max_gen"], data["max_gen"])
                self._lineage_data[lid]["last"] = sim_day
                if data["apex"]:
                    self._lineage_data[lid]["apex"] = True

    def check_notable_creature(self, creature, sim_day):
        """Check if a dying creature holds any records."""
        conn = sqlite3.connect(DB_PATH)
        c    = conn.cursor()

        if creature.species_name == "protoceratops":
            if creature.age > self._record_holders["oldest_proto"]:
                self._record_holders["oldest_proto"] = creature.age
                c.execute("""
                    INSERT INTO notable_creatures
                    (run_id, species, record_type, value, lineage_id,
                     generation, sim_day, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (self.run_id, "protoceratops", "oldest",
                      round(creature.age, 1), creature.lineage_id,
                      creature.generation, sim_day,
                      f"Oldest Proto: {creature.age:.1f} days, "
                      f"Lineage {creature.lineage_id} Gen {creature.generation}"))

        elif creature.species_name == "velociraptor":
            if creature.kill_count > self._record_holders["most_kills"]:
                self._record_holders["most_kills"] = creature.kill_count
                c.execute("""
                    INSERT INTO notable_creatures
                    (run_id, species, record_type, value, lineage_id,
                     generation, sim_day, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (self.run_id, "velociraptor", "most_kills",
                      creature.kill_count, creature.lineage_id,
                      creature.generation, sim_day,
                      f"Most Kills: {creature.kill_count}, "
                      f"Age {creature.age:.1f}, "
                      f"Apex: {creature.is_apex}"))

        elif creature.species_name == "oviraptor":
            if creature.kill_count > self._record_holders["most_eggs"]:
                self._record_holders["most_eggs"] = creature.kill_count
                c.execute("""
                    INSERT INTO notable_creatures
                    (run_id, species, record_type, value, lineage_id,
                     generation, sim_day, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (self.run_id, "oviraptor", "most_eggs_stolen",
                      creature.kill_count, creature.lineage_id,
                      creature.generation, sim_day,
                      f"Most Eggs Stolen: {creature.kill_count}, "
                      f"Age {creature.age:.1f}"))

        conn.commit()
        conn.close()

    def flush_lineages(self, sim_day):
        """Write all lineage data to DB — call at end of run or periodically."""
        conn = sqlite3.connect(DB_PATH)
        c    = conn.cursor()
        for lid, data in self._lineage_data.items():
            c.execute("""
                INSERT OR REPLACE INTO lineages
                (run_id, lineage_id, first_seen_day, last_seen_day,
                 peak_population, max_generation, went_apex)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (self.run_id, lid, data["first"], data["last"],
                  data["peak"], data["max_gen"], int(data["apex"])))
        conn.commit()
        conn.close()