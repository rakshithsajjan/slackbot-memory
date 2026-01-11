# Memory System Web Interface

A beautiful web interface to visualize and explore your memory graph.

## Features

- 📊 **Interactive Graph Visualization** - See your memory nodes and relationships
- 🔍 **Search** - Find nodes by title
- 📝 **Node Details** - Click any node to see detailed information
- 🔗 **Relationship Explorer** - View incoming and outgoing connections
- 📈 **Statistics Dashboard** - Overview of your memory system
- 🎯 **Pattern Analysis** - See top patterns and routines
- ⏰ **Recent Observations** - Browse your latest captured moments
- 💬 **Query Interface** - Ask questions about your memories

## Quick Start

### 1. Install Dependencies

```bash
cd memory/
pip install flask
```

(Flask should already be in `requirements.txt`)

### 2. Run the Web Server

```bash
# Unified CLI (recommended)
python cli/memory.py web --db memory.sqlite

# Or directly
python tests/web/app.py --db memory.sqlite

# Custom host and port
python cli/memory.py web --db memory.sqlite --port 8080

# Debug mode
python tests/web/app.py --db memory.sqlite --debug
```

### 3. Open Your Browser

Navigate to: **http://localhost:5000**

## Interface Overview

### 🎨 Graph Visualization

The main graph shows:
- **Nodes** - Color-coded by type:
  - 🔵 Blue = Entities (people, companies, apps)
  - 🟢 Green = Events (what happened)
  - 🟣 Purple = Topics (subject matters)
  - 🟡 Yellow = Claims (facts, preferences)
  - 🔴 Red = Commitments (future obligations)
  - 🟠 Orange = Procedures (how-tos)
  
- **Edges** - Relationships between nodes with labeled types

**Interactions:**
- **Click** a node to see details
- **Drag** to explore the graph
- **Scroll** to zoom in/out
- **Filter** by node type using the dropdown

### 🔍 Search

Real-time search as you type. Results show:
- Node title
- Node type
- Click to view details

### 📊 Statistics

Dashboard cards showing:
- Total observations
- Total memory nodes
- Total relationships
- Total patterns detected

### 📑 Tabs

**Top Patterns:**
- Most frequent interactions
- Routines detected
- Repetition counts

**Recent Observations:**
- Latest captured moments
- OCR text
- App context
- Duration

**Query Memory:**
- Ask natural language questions
- See which memory types were searched
- View results by memory type

## API Endpoints

The web interface exposes a REST API:

### GET `/api/stats`
Get memory statistics

### GET `/api/graph?limit=100&type=entity`
Get graph data for visualization
- `limit` - Max nodes to return
- `type` - Filter by node type (optional)

### GET `/api/node/<node_id>`
Get detailed info about a specific node

### GET `/api/search?q=query&limit=20`
Search nodes by title

### GET `/api/observations?limit=50`
Get recent observations

### GET `/api/patterns?limit=20`
Get top patterns

### POST `/api/query`
Query the memory system
```json
{
  "query": "what did I do with Mom?",
  "types": ["episodic", "semantic"]
}
```

## Architecture

```
tests/web/
├── app.py          # Flask application & API routes
├── templates/
│   └── index.html  # Main UI
└── static/
    └── app.js      # Frontend JavaScript
```

**Tech Stack:**
- **Backend**: Flask (Python)
- **Frontend**: HTML + Tailwind CSS + Vanilla JS
- **Graph Viz**: Vis.js Network
- **Data**: SQLite queries through memory.core API

## Customization

### Change Graph Colors

Edit `app.js`, find the `groups` section:

```javascript
groups: {
    entity: { color: { background: '#60A5FA', border: '#3B82F6' } },
    // Add your custom colors here
}
```

### Adjust Graph Physics

In `app.js`, modify the `physics` settings:

```javascript
physics: {
    barnesHut: {
        gravitationalConstant: -2000,  // Adjust repulsion
        springLength: 95,              // Adjust edge length
        // ...
    }
}
```

### Add Custom Endpoints

In `app.py`, add new routes:

```python
@app.route('/api/custom')
def api_custom():
    # Your custom logic
    return jsonify({'data': 'value'})
```

## Tips

- **Large graphs**: Use the node type filter to focus on specific types
- **Slow loading**: Reduce the limit parameter (default 100 nodes)
- **Find specific nodes**: Use the search feature instead of browsing
- **Explore relationships**: Click nodes to see their connections in detail

## Troubleshooting

**Port already in use:**
```bash
python cli/memory.py web --db memory.sqlite --port 5001
```

**Database not found:**
```bash
# Check your database path
ls -la memory.sqlite

# Or create one with demo data
python tests/populate_demo.py --db demo.sqlite
python cli/memory.py web --db demo.sqlite
```

**Graph not loading:**
- Check browser console (F12) for errors
- Ensure Flask server is running
- Verify database has nodes and edges

## Future Enhancements

- [ ] Timeline view for temporal exploration
- [ ] Export graph as image
- [ ] Advanced filtering (by date, importance, etc.)
- [ ] Cluster detection visualization
- [ ] Real-time updates via WebSockets
- [ ] Multi-database comparison
- [ ] Custom query builder UI

---

**Built with**: Flask • Vis.js • Tailwind CSS

