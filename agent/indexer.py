import sqlite3


class FrameIndexer:
    def __init__(self, db_path=":memory:"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS frames (
                frame_id INTEGER PRIMARY KEY,
                timestamp TEXT,
                zone TEXT,
                altitude_m REAL,
                lat REAL,
                lon REAL,
                battery_pct INTEGER,
                description TEXT,
                objects_csv TEXT,
                event_type TEXT,
                severity TEXT,
                alert_reason TEXT,
                recommended_action TEXT
            )
        """)
        self.conn.commit()

    def add_record(self, r):
        self.conn.execute("""
            INSERT OR REPLACE INTO frames VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            r["frame_id"], r["timestamp"], r["zone"],
            r.get("altitude_m", 0), r.get("lat", 0), r.get("lon", 0),
            r.get("battery_pct", 100), r["description"],
            ", ".join(r.get("objects", [])),
            r.get("event_type", "Observation"),
            r.get("severity", "INFO"),
            r.get("alert_reason", ""),
            r.get("recommended_action", ""),
        ))
        self.conn.commit()

    def get_all(self):
        rows = self.conn.execute("SELECT * FROM frames ORDER BY timestamp ASC").fetchall()
        return [dict(row) for row in rows]

    def search(self, keyword="", zone="All Zones", severity="All"):
        q = "SELECT * FROM frames WHERE 1=1"
        params = []
        if keyword.strip():
            like = f"%{keyword.strip()}%"
            q += " AND (description LIKE ? OR objects_csv LIKE ? OR event_type LIKE ?)"
            params.extend([like, like, like])
        if zone != "All Zones":
            q += " AND zone = ?"
            params.append(zone)
        if severity != "All":
            q += " AND severity = ?"
            params.append(severity)
        q += " ORDER BY timestamp ASC"
        return [dict(row) for row in self.conn.execute(q, params).fetchall()]
