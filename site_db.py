import sqlite3
from dataclasses import dataclass
from typing import Optional, List, Tuple


@dataclass(frozen=True)
class TagInfo:
    id: int
    name: str

    def __repr__(self) -> str:
        return f"TagInfo(id={self.id}, name='{self.name}')"


class SiteDB:
    """
    Minimal manager for tags and (site_name, tag_id) relationships.

    - Foreign keys enabled (PRAGMA foreign_keys = ON).
    - Writes do NOT auto-commit; caller must call commit().
    - Methods that modify DB return None on success or sqlite3.Error on failure.
    """

    DDL = (
        "CREATE TABLE IF NOT EXISTS tags_t("
        "  tag_id INTEGER PRIMARY KEY, "
        "  tag_name VARCHAR(64) UNIQUE NOT NULL"
        ")",
        "CREATE TABLE IF NOT EXISTS site_tags_t("
        "  site_name VARCHAR(256) NOT NULL, "
        "  tag_id INTEGER NOT NULL, "
        "  PRIMARY KEY(site_name, tag_id), "
        "  FOREIGN KEY(tag_id) REFERENCES tags_t(tag_id)"
        ")",
        "CREATE INDEX IF NOT EXISTS idx_st_tag_id ON site_tags_t(tag_id)"
    )

    def __init__(self, db_location: str):
        self._con = sqlite3.connect(db_location)
        self._con.execute("PRAGMA foreign_keys = ON")
        self._cur = self._con.cursor()
        for sql in self.DDL:
            self._cur.execute(sql)

    def __enter__(self) -> "SiteDB":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def close(self) -> None:
        self._con.close()

    # ---- Queries ----
    def get_sites_by_tag_id(self, tag_id: int) -> list[str]:
        return [row[0] for row in self._cur.execute(
            "SELECT site_name FROM site_tags_t WHERE tag_id = ?", (tag_id,)
        ).fetchall()]

    def get_tags_by_site_name(self, site_name: str) -> list[TagInfo]:
        return [TagInfo(id_, name) for id_, name in self._cur.execute(
            "SELECT t.tag_id, t.tag_name FROM tags_t t "
            "JOIN site_tags_t st ON t.tag_id = st.tag_id "
            "WHERE st.site_name = ?", (site_name,)
        ).fetchall()]

    def get_all_tags(self) -> List[TagInfo]:
        return [TagInfo(id_, name) for id_, name in self._cur.execute(
            "SELECT tag_id, tag_name FROM tags_t"
        ).fetchall()]


    def get_tag_id_by_name(self, name: str):
        (id,) = self._cur.execute("SELECT tag_id FROM tags_t WHERE tag_name = ?", (name,)).fetchone()
        return id

    def has_tag_by_name(self, name: str) -> bool:
        return self._cur.execute(
            "SELECT 1 FROM tags_t WHERE tag_name = ?", (name,)
        ).fetchone() is not None


    def rename_tag_by_name(self, old_name: str, new_name: str) -> bool:
        if self.has_tag_by_name(old_name) is False:
            return False

        self._cur.execute("UPDATE tags_t SET tag_name = ? WHERE tag_name = ?", (new_name, old_name))
        return True

    # ---- Mutations (return None on success, sqlite3.Error on failure) ----
    def add_tag(self, name: str) -> Optional[sqlite3.Error]:
        try:
            self._cur.execute("INSERT INTO tags_t(tag_name) VALUES (?)", (name,))
            return None
        except sqlite3.Error as e:
            return e

    def remove_tag_by_id(self, tag_id: int) -> Optional[sqlite3.Error]:
        try:
            self._cur.execute("DELETE FROM site_tags_t WHERE tag_id = ?", (tag_id,))
            self._cur.execute("DELETE FROM tags_t WHERE tag_id = ?", (tag_id,))
            return None

        except sqlite3.Error as e:
            return e

    def add_tag_to_site(self, tag_id: int, site_name: str) -> Optional[sqlite3.Error]:
        try:
            self._cur.execute(
                "INSERT INTO site_tags_t(site_name, tag_id) VALUES (?, ?)",
                (site_name, tag_id)
            )
            return None
        except sqlite3.Error as e:
            return e

    def remove_tag_from_site(self, tag_id: int, site_name: str) -> Optional[sqlite3.Error]:
        try:
            self._cur.execute(
                "DELETE FROM site_tags_t WHERE site_name = ? AND tag_id = ?",
                (site_name, tag_id)
            )
            return None
        except sqlite3.Error as e:
            return e

    # ---- Transactions ----
    def commit(self) -> None:
        self._con.commit()
