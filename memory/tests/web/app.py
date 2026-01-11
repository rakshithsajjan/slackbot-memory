"""
Web interface for visualizing the memory graph.

Usage: python web/app.py --db memory.sqlite
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Dict, List, Any

from flask import Flask, render_template, jsonify, request

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from core import database
from core.retrieval import query, strategies

app = Flask(__name__, template_folder='templates', static_folder='static')
DB_PATH = None  # Set at runtime


@app.route('/')
def index():
    """Main page with graph visualization."""
    stats = query.get_memory_stats(DB_PATH)
    return render_template('index.html', stats=stats)


@app.route('/api/stats')
def api_stats():
    """Get memory statistics."""
    stats = query.get_memory_stats(DB_PATH)
    return jsonify(stats)


@app.route('/api/graph')
def api_graph():
    """Get graph data for visualization."""
    limit = request.args.get('limit', 100, type=int)
    node_type = request.args.get('type', None)
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Get nodes
    if node_type:
        cur.execute(
            "SELECT * FROM nodes WHERE type = ? LIMIT ?",
            (node_type, limit)
        )
    else:
        cur.execute("SELECT * FROM nodes LIMIT ?", (limit,))
    
    nodes = [dict(row) for row in cur.fetchall()]
    
    # Get edges for these nodes
    node_ids = [n['node_id'] for n in nodes]
    if node_ids:
        placeholders = ','.join('?' * len(node_ids))
        cur.execute(
            f"""
            SELECT * FROM edges 
            WHERE from_node_id IN ({placeholders}) 
            AND to_node_id IN ({placeholders})
            """,
            node_ids + node_ids
        )
        edges = [dict(row) for row in cur.fetchall()]
    else:
        edges = []
    
    conn.close()
    
    # Format for vis.js
    graph_data = {
        'nodes': [
            {
                'id': n['node_id'],
                'label': n['title'][:30],
                'title': n['title'],  # Tooltip
                'group': n['type'],
                'data': n
            }
            for n in nodes
        ],
        'edges': [
            {
                'from': e['from_node_id'],
                'to': e['to_node_id'],
                'label': e['edge_type'],
                'title': e['edge_type'],
                'arrows': 'to',
                'data': e
            }
            for e in edges
        ]
    }
    
    return jsonify(graph_data)


@app.route('/api/node/<int:node_id>')
def api_node_detail(node_id):
    """Get detailed information about a node."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Get node
    cur.execute("SELECT * FROM nodes WHERE node_id = ?", (node_id,))
    node = dict(cur.fetchone())
    
    # Parse JSON fields
    if node.get('data_json'):
        node['data_json'] = json.loads(node['data_json'])
    
    # Get edges
    cur.execute(
        """
        SELECT e.*, n.title as target_title, n.type as target_type
        FROM edges e
        JOIN nodes n ON e.to_node_id = n.node_id
        WHERE e.from_node_id = ?
        """,
        (node_id,)
    )
    outgoing_edges = [dict(row) for row in cur.fetchall()]
    
    cur.execute(
        """
        SELECT e.*, n.title as source_title, n.type as source_type
        FROM edges e
        JOIN nodes n ON e.from_node_id = n.node_id
        WHERE e.to_node_id = ?
        """,
        (node_id,)
    )
    incoming_edges = [dict(row) for row in cur.fetchall()]
    
    # Get evidence
    cur.execute(
        """
        SELECT e.* FROM evidence_objects e
        JOIN evidence_links el ON e.evidence_id = el.evidence_id
        WHERE el.node_id = ?
        """,
        (node_id,)
    )
    evidence = [dict(row) for row in cur.fetchall()]
    
    conn.close()
    
    return jsonify({
        'node': node,
        'outgoing_edges': outgoing_edges,
        'incoming_edges': incoming_edges,
        'evidence': evidence
    })


@app.route('/api/search')
def api_search():
    """Search nodes by title."""
    q = request.args.get('q', '')
    node_type = request.args.get('type', None)
    limit = request.args.get('limit', 20, type=int)
    
    if not q:
        return jsonify({'nodes': []})
    
    nodes = database.get_nodes(DB_PATH, node_type=node_type, title_query=q, limit=limit)
    return jsonify({'nodes': nodes})


@app.route('/api/observations')
def api_observations():
    """Get recent observations."""
    limit = request.args.get('limit', 50, type=int)
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    cur.execute(
        "SELECT * FROM observations ORDER BY t_start DESC LIMIT ?",
        (limit,)
    )
    observations = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    return jsonify({'observations': observations})


@app.route('/api/patterns')
def api_patterns():
    """Get top patterns."""
    limit = request.args.get('limit', 20, type=int)
    patterns = database.get_top_patterns(DB_PATH, limit=limit)
    return jsonify({'patterns': patterns})


@app.route('/api/query', methods=['POST'])
def api_query():
    """Query the memory system."""
    data = request.json
    q = data.get('query', '')
    memory_types = data.get('types', None)
    
    if not q:
        return jsonify({'error': 'No query provided'}), 400
    
    result = strategies.retrieve_memory(DB_PATH, q, memory_types=memory_types)
    return jsonify(result)


@app.route('/api/evidence')
def api_evidence():
    """Get evidence objects."""
    limit = request.args.get('limit', 50, type=int)
    evidence_type = request.args.get('type', None)
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    sql = "SELECT * FROM evidence_objects WHERE 1=1"
    params = []
    
    if evidence_type:
        sql += " AND type = ?"
        params.append(evidence_type)
    
    sql += " ORDER BY t DESC LIMIT ?"
    params.append(limit)
    
    cur.execute(sql, params)
    evidence_list = []
    for row in cur.fetchall():
        ev = dict(row)
        if ev.get('content_json'):
            ev['content_json'] = json.loads(ev['content_json'])
        evidence_list.append(ev)
    
    conn.close()
    
    return jsonify({'evidence': evidence_list})


@app.route('/api/evidence/<int:evidence_id>')
def api_evidence_detail(evidence_id):
    """Get detailed information about an evidence object."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Get evidence object
    cur.execute("SELECT * FROM evidence_objects WHERE evidence_id = ?", (evidence_id,))
    evidence_row = cur.fetchone()
    if not evidence_row:
        conn.close()
        return jsonify({'error': 'Evidence not found'}), 404
    
    evidence = dict(evidence_row)
    if evidence.get('content_json'):
        evidence['content_json'] = json.loads(evidence['content_json'])
    
    # Get source observation
    source_obs = None
    if evidence.get('source_observation_id'):
        cur.execute("SELECT * FROM observations WHERE observation_id = ?", 
                   (evidence['source_observation_id'],))
        obs_row = cur.fetchone()
        if obs_row:
            source_obs = dict(obs_row)
    
    # Get linked nodes
    cur.execute("""
        SELECT n.* FROM nodes n
        JOIN evidence_links el ON n.node_id = el.node_id
        WHERE el.evidence_id = ?
    """, (evidence_id,))
    linked_nodes = [dict(row) for row in cur.fetchall()]
    
    # Get linked edges
    cur.execute("""
        SELECT e.*, 
               n1.title as from_title, n1.type as from_type,
               n2.title as to_title, n2.type as to_type
        FROM edges e
        JOIN evidence_links el ON e.edge_id = el.edge_id
        JOIN nodes n1 ON e.from_node_id = n1.node_id
        JOIN nodes n2 ON e.to_node_id = n2.node_id
        WHERE el.evidence_id = ?
    """, (evidence_id,))
    linked_edges = [dict(row) for row in cur.fetchall()]
    
    conn.close()
    
    return jsonify({
        'evidence': evidence,
        'source_observation': source_obs,
        'linked_nodes': linked_nodes,
        'linked_edges': linked_edges
    })


@app.route('/api/blobs')
def api_blobs():
    """Get blobs (raw evidence)."""
    limit = request.args.get('limit', 50, type=int)
    blob_type = request.args.get('type', None)
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    sql = "SELECT * FROM blobs WHERE 1=1"
    params = []
    
    if blob_type:
        sql += " AND type = ?"
        params.append(blob_type)
    
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    
    cur.execute(sql, params)
    blobs = []
    for row in cur.fetchall():
        blob = dict(row)
        if blob.get('metadata_json'):
            blob['metadata_json'] = json.loads(blob['metadata_json'])
        blobs.append(blob)
    
    conn.close()
    
    return jsonify({'blobs': blobs})


@app.route('/api/blob/<int:blob_id>')
def api_blob_detail(blob_id):
    """Get detailed information about a blob."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Get blob
    cur.execute("SELECT * FROM blobs WHERE blob_id = ?", (blob_id,))
    blob_row = cur.fetchone()
    if not blob_row:
        conn.close()
        return jsonify({'error': 'Blob not found'}), 404
    
    blob = dict(blob_row)
    if blob.get('metadata_json'):
        blob['metadata_json'] = json.loads(blob['metadata_json'])
    
    # Get linked observations
    cur.execute("""
        SELECT o.* FROM observations o
        JOIN observation_blobs ob ON o.observation_id = ob.observation_id
        WHERE ob.blob_id = ?
    """, (blob_id,))
    observations = [dict(row) for row in cur.fetchall()]
    
    conn.close()
    
    return jsonify({
        'blob': blob,
        'observations': observations
    })


@app.route('/api/aliases')
def api_aliases():
    """Get entity aliases."""
    entity_id = request.args.get('entity_id', None, type=int)
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    if entity_id:
        cur.execute("""
            SELECT a.*, n.title as entity_title 
            FROM aliases a
            JOIN nodes n ON a.entity_node_id = n.node_id
            WHERE a.entity_node_id = ?
        """, (entity_id,))
    else:
        cur.execute("""
            SELECT a.*, n.title as entity_title 
            FROM aliases a
            JOIN nodes n ON a.entity_node_id = n.node_id
            ORDER BY a.last_seen_at DESC
            LIMIT 100
        """)
    
    aliases = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    return jsonify({'aliases': aliases})


@app.route('/api/evidence_links')
def api_evidence_links():
    """Get evidence links with details."""
    limit = request.args.get('limit', 100, type=int)
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    cur.execute("""
        SELECT 
            el.*,
            n.title as node_title, n.type as node_type,
            e.evidence_id as ev_id, e.type as evidence_type, e.content_text,
            o.observation_id as obs_id, o.mini_summary
        FROM evidence_links el
        LEFT JOIN nodes n ON el.node_id = n.node_id
        LEFT JOIN evidence_objects e ON el.evidence_id = e.evidence_id
        LEFT JOIN observations o ON el.observation_id = o.observation_id
        LIMIT ?
    """, (limit,))
    
    links = [dict(row) for row in cur.fetchall()]
    conn.close()
    
    return jsonify({'evidence_links': links})


def main():
    parser = argparse.ArgumentParser(description="Memory System Web Interface")
    parser.add_argument('--db', default='example_memory.sqlite', help='Path to SQLite database')
    parser.add_argument('--host', default='127.0.0.1', help='Host to bind to')
    parser.add_argument('--port', type=int, default=5000, help='Port to bind to')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    args = parser.parse_args()
    
    global DB_PATH
    DB_PATH = args.db
    
    print(f"\n🚀 Memory System Web Interface")
    print(f"📊 Database: {args.db}")
    print(f"🌐 URL: http://{args.host}:{args.port}")
    print(f"\nPress Ctrl+C to stop\n")
    
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == '__main__':
    main()

