"""
Write a scenario's two SQLite databases.

erp.db is the mock ERP: what the company believes is in stock, per location and SKU, and the
location master data a counting robot may use (the marker id that labels each location).

truth.db is the ground truth: every pallet as it stands in the simulated world, with its pose,
whether it can be seen from the aisle, the occluders, the markers' poses and the answer key of
injected discrepancies. Only the evaluation reads it; the robot never does. Poses are in
Gazebo's world frame, on which the robot's map frame starts (docs/01-navigation.md): a label's
centre and the direction its face points (yaw, about z); an occluder's centre and its size.

Rows are written in a fixed order, so the same inventory always gives the same files.
"""
import os
import sqlite3

ERP_SCHEMA = """
CREATE TABLE skus (sku TEXT PRIMARY KEY);
CREATE TABLE locations (address TEXT PRIMARY KEY, rack TEXT NOT NULL, bay INTEGER NOT NULL,
                        level INTEGER NOT NULL, marker_id INTEGER NOT NULL UNIQUE);
CREATE TABLE stock (address TEXT NOT NULL REFERENCES locations (address),
                    sku TEXT NOT NULL REFERENCES skus (sku),
                    quantity INTEGER NOT NULL CHECK (quantity > 0),
                    PRIMARY KEY (address, sku));
"""

TRUTH_SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE locations (address TEXT PRIMARY KEY, rack TEXT NOT NULL, bay INTEGER NOT NULL,
                        level INTEGER NOT NULL, marker_id INTEGER NOT NULL UNIQUE,
                        marker_x REAL, marker_y REAL, marker_z REAL, marker_yaw REAL);
CREATE TABLE pallets (pallet_id TEXT PRIMARY KEY, address TEXT NOT NULL, slot INTEGER NOT NULL,
                      sku TEXT NOT NULL, visible INTEGER NOT NULL,
                      label_x REAL, label_y REAL, label_z REAL, label_yaw REAL,
                      UNIQUE (address, slot));
CREATE TABLE occluders (occluder_id TEXT PRIMARY KEY, hides_address TEXT NOT NULL,
                        hides_slot INTEGER NOT NULL, x REAL, y REAL, z REAL,
                        size_x REAL, size_y REAL, size_z REAL);
CREATE TABLE discrepancies (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, address TEXT NOT NULL,
                            sku TEXT NOT NULL, pallet_id TEXT NOT NULL, detail TEXT NOT NULL);
"""


def _create(path, schema):
    if os.path.exists(path):
        os.remove(path)
    db = sqlite3.connect(path)
    db.executescript(schema)
    return db


def write_erp(path, inventory):
    """Write the mock ERP database of an Inventory."""
    db = _create(path, ERP_SCHEMA)
    db.executemany('INSERT INTO skus VALUES (?)', [(s,) for s in inventory.catalog])
    db.executemany('INSERT INTO locations VALUES (?, ?, ?, ?, ?)',
                   [(loc.address, loc.rack, loc.bay, loc.level, loc.marker_id)
                    for loc in inventory.locations])
    db.executemany('INSERT INTO stock VALUES (?, ?, ?)',
                   [(a, s, q) for (a, s), q in sorted(inventory.erp.items())])
    db.commit()
    db.close()


def write_truth(path, inventory, meta, poses):
    """
    Write the ground-truth database of an Inventory.

    meta: {key: value} about the scenario (name, seed, ...).
    poses: from the scene writer: {'markers': {address: (x, y, z, yaw)},
    'pallets': {pallet_id: (x, y, z, yaw)}, 'occluders': [(id, address, slot, x, y, z,
    size_x, size_y, size_z)]}.
    """
    db = _create(path, TRUTH_SCHEMA)
    db.executemany('INSERT INTO meta VALUES (?, ?)', sorted((k, str(v)) for k, v in meta.items()))
    db.executemany('INSERT INTO locations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                   [(loc.address, loc.rack, loc.bay, loc.level, loc.marker_id,
                     *poses['markers'][loc.address]) for loc in inventory.locations])
    hidden = set(inventory.hidden)
    db.executemany('INSERT INTO pallets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                   [(p.pallet_id, p.address, p.slot, p.sku, int((p.address, p.slot) not in hidden),
                     *poses['pallets'][p.pallet_id])
                    for p in sorted(inventory.pallets, key=lambda p: p.pallet_id)])
    db.executemany('INSERT INTO occluders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', poses['occluders'])
    db.executemany('INSERT INTO discrepancies (kind, address, sku, pallet_id, detail) '
                   'VALUES (?, ?, ?, ?, ?)',
                   [(d.kind, d.address, d.sku, d.pallet_id, d.detail)
                    for d in inventory.discrepancies])
    db.commit()
    db.close()


def dump(path):
    """Return the database as SQL text: a canonical form for comparing two files."""
    db = sqlite3.connect(path)
    try:
        return '\n'.join(db.iterdump())
    finally:
        db.close()
