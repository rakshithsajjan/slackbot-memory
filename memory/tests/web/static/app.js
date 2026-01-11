// Graph visualization
let network = null;
let nodes = null;
let edges = null;

// Initialize the graph
function initGraph() {
    const container = document.getElementById('graph');
    
    const data = {
        nodes: new vis.DataSet([]),
        edges: new vis.DataSet([])
    };
    
    const options = {
        nodes: {
            shape: 'dot',
            size: 20,
            font: {
                size: 14,
                color: '#333'
            },
            borderWidth: 2,
            shadow: true
        },
        edges: {
            width: 2,
            shadow: true,
            smooth: {
                type: 'continuous'
            }
        },
        groups: {
            entity: { color: { background: '#60A5FA', border: '#3B82F6' } },
            event: { color: { background: '#34D399', border: '#10B981' } },
            topic: { color: { background: '#A78BFA', border: '#8B5CF6' } },
            claim: { color: { background: '#FBBF24', border: '#F59E0B' } },
            commitment: { color: { background: '#F87171', border: '#EF4444' } },
            session: { color: { background: '#6EE7B7', border: '#34D399' } },
            artifact: { color: { background: '#FCD34D', border: '#FBBF24' } },
            procedure: { color: { background: '#FB923C', border: '#F97316' } }
        },
        physics: {
            stabilization: false,
            barnesHut: {
                gravitationalConstant: -2000,
                centralGravity: 0.3,
                springLength: 95,
                springConstant: 0.04,
                damping: 0.09
            }
        },
        interaction: {
            hover: true,
            tooltipDelay: 100
        }
    };
    
    network = new vis.Network(container, data, options);
    nodes = data.nodes;
    edges = data.edges;
    
    // Handle node click
    network.on('click', function(params) {
        if (params.nodes.length > 0) {
            const nodeId = params.nodes[0];
            loadNodeDetails(nodeId);
        }
    });
    
    loadGraph();
}

// Load graph data from API
async function loadGraph() {
    const nodeType = document.getElementById('nodeTypeFilter').value;
    const url = nodeType ? `/api/graph?type=${nodeType}&limit=100` : '/api/graph?limit=100';
    
    try {
        const response = await fetch(url);
        const data = await response.json();
        
        nodes.clear();
        edges.clear();
        nodes.add(data.nodes);
        edges.add(data.edges);
        
        network.fit();
    } catch (error) {
        console.error('Error loading graph:', error);
    }
}

// Load node details
async function loadNodeDetails(nodeId) {
    try {
        const response = await fetch(`/api/node/${nodeId}`);
        const data = await response.json();
        
        const detailsDiv = document.getElementById('nodeDetails');
        
        let html = `
            <div class="space-y-4">
                <div>
                    <h4 class="font-bold text-lg text-gray-800">${data.node.title}</h4>
                    <span class="inline-block px-2 py-1 text-xs rounded bg-blue-100 text-blue-800 mt-1">
                        ${data.node.type}
                    </span>
                </div>
        `;
        
        if (data.node.data_json) {
            html += `
                <div>
                    <h5 class="font-semibold text-gray-700 mb-1">Data:</h5>
                    <pre class="bg-gray-50 p-2 rounded text-xs overflow-x-auto">${JSON.stringify(data.node.data_json, null, 2)}</pre>
                </div>
            `;
        }
        
        if (data.outgoing_edges.length > 0) {
            html += `
                <div>
                    <h5 class="font-semibold text-gray-700 mb-2">Outgoing Relationships:</h5>
                    <ul class="space-y-1">
            `;
            data.outgoing_edges.forEach(edge => {
                html += `
                    <li class="text-sm">
                        <span class="font-mono text-xs bg-purple-100 px-1 rounded">${edge.edge_type}</span>
                        → ${edge.target_title} (${edge.target_type})
                    </li>
                `;
            });
            html += '</ul></div>';
        }
        
        if (data.incoming_edges.length > 0) {
            html += `
                <div>
                    <h5 class="font-semibold text-gray-700 mb-2">Incoming Relationships:</h5>
                    <ul class="space-y-1">
            `;
            data.incoming_edges.forEach(edge => {
                html += `
                    <li class="text-sm">
                        ${edge.source_title} (${edge.source_type})
                        → <span class="font-mono text-xs bg-purple-100 px-1 rounded">${edge.edge_type}</span>
                    </li>
                `;
            });
            html += '</ul></div>';
        }
        
        if (data.evidence.length > 0) {
            html += `
                <div>
                    <h5 class="font-semibold text-gray-700 mb-2">Evidence:</h5>
                    <ul class="space-y-2">
            `;
            data.evidence.forEach(ev => {
                html += `
                    <li class="text-sm bg-yellow-50 p-2 rounded">
                        <div class="font-medium">${ev.type}</div>
                        <div class="text-gray-600">${ev.content_text || 'No text'}</div>
                    </li>
                `;
            });
            html += '</ul></div>';
        }
        
        html += '</div>';
        detailsDiv.innerHTML = html;
        
    } catch (error) {
        console.error('Error loading node details:', error);
    }
}

// Search functionality
let searchTimeout = null;
async function handleSearch(event) {
    clearTimeout(searchTimeout);
    
    const query = event.target.value.trim();
    if (query.length < 2) {
        document.getElementById('searchResults').innerHTML = '';
        return;
    }
    
    searchTimeout = setTimeout(async () => {
        try {
            const response = await fetch(`/api/search?q=${encodeURIComponent(query)}&limit=10`);
            const data = await response.json();
            
            const resultsDiv = document.getElementById('searchResults');
            
            if (data.nodes.length === 0) {
                resultsDiv.innerHTML = '<p class="text-sm text-gray-500">No results found</p>';
                return;
            }
            
            let html = '<div class="space-y-1">';
            data.nodes.forEach(node => {
                html += `
                    <div class="p-2 hover:bg-gray-50 rounded cursor-pointer text-sm" onclick="loadNodeDetails(${node.node_id})">
                        <div class="font-medium">${node.title}</div>
                        <div class="text-xs text-gray-500">${node.type}</div>
                    </div>
                `;
            });
            html += '</div>';
            
            resultsDiv.innerHTML = html;
        } catch (error) {
            console.error('Error searching:', error);
        }
    }, 300);
}

// Load patterns
async function loadPatterns() {
    try {
        const response = await fetch('/api/patterns?limit=20');
        const data = await response.json();
        
        const patternsDiv = document.getElementById('patternsList');
        
        if (data.patterns.length === 0) {
            patternsDiv.innerHTML = '<p class="text-gray-500">No patterns found</p>';
            return;
        }
        
        let html = '<div class="space-y-3">';
        data.patterns.forEach(pattern => {
            html += `
                <div class="border-l-4 border-orange-500 pl-4 py-2">
                    <div class="font-mono text-sm font-bold">${pattern.key}</div>
                    <div class="text-sm text-gray-600 mt-1">${pattern.summary || 'No summary'}</div>
                    <div class="flex gap-4 mt-2 text-xs text-gray-500">
                        <span>🔁 ${pattern.repeat_count} times</span>
                        <span>📊 Score: ${pattern.score.toFixed(1)}</span>
                        <span>🔍 Retrieved: ${pattern.retrieval_count}x</span>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        
        patternsDiv.innerHTML = html;
    } catch (error) {
        console.error('Error loading patterns:', error);
    }
}

// Load observations
async function loadObservations() {
    try {
        const response = await fetch('/api/observations?limit=20');
        const data = await response.json();
        
        const obsDiv = document.getElementById('observationsList');
        
        if (data.observations.length === 0) {
            obsDiv.innerHTML = '<p class="text-gray-500">No observations found</p>';
            return;
        }
        
        let html = '<div class="space-y-3">';
        data.observations.forEach((obs, idx) => {
            const duration = (obs.t_end - obs.t_start).toFixed(1);
            const obsId = `obs-${idx}`;
            
            html += `
                <div class="border rounded p-3 hover:bg-gray-50">
                    <div class="flex justify-between items-start mb-2 cursor-pointer" onclick="toggleObservation('${obsId}')">
                        <span class="font-medium text-sm">${obs.mini_summary || 'No summary'}</span>
                        <div class="flex items-center gap-2">
                            <span class="text-xs text-gray-500">${duration}s</span>
                            <span class="text-xs text-blue-600" id="${obsId}-toggle">▼</span>
                        </div>
                    </div>
                    
                    <div id="${obsId}" class="hidden space-y-2">
                        ${obs.app_context ? `
                            <div class="bg-blue-50 p-2 rounded">
                                <div class="text-xs font-semibold text-blue-800">App Context:</div>
                                <div class="text-xs text-blue-900">${obs.app_context}</div>
                            </div>
                        ` : ''}
                        
                        ${obs.ocr_text ? `
                            <div class="bg-gray-50 p-2 rounded">
                                <div class="text-xs font-semibold text-gray-700">OCR Text:</div>
                                <div class="text-xs text-gray-800 whitespace-pre-wrap">${obs.ocr_text}</div>
                            </div>
                        ` : ''}
                        
                        ${obs.detailed_summary ? `
                            <div class="bg-purple-50 p-2 rounded">
                                <div class="text-xs font-semibold text-purple-800">Detailed Summary:</div>
                                <div class="text-xs text-purple-900">${obs.detailed_summary}</div>
                            </div>
                        ` : ''}
                        
                        <div class="bg-gray-50 p-2 rounded">
                            <div class="text-xs font-semibold text-gray-700">Timing:</div>
                            <div class="text-xs text-gray-800">
                                Start: ${obs.t_start.toFixed(2)}s | End: ${obs.t_end.toFixed(2)}s | Duration: ${duration}s
                            </div>
                        </div>
                        
                        ${obs.video_path ? `
                            <div class="bg-green-50 p-2 rounded">
                                <div class="text-xs font-semibold text-green-800">Video:</div>
                                <div class="text-xs text-green-900 break-all">${obs.video_path}</div>
                            </div>
                        ` : ''}
                    </div>
                </div>
            `;
        });
        html += '</div>';
        
        obsDiv.innerHTML = html;
    } catch (error) {
        console.error('Error loading observations:', error);
    }
}

// Toggle observation details
function toggleObservation(obsId) {
    const detailsDiv = document.getElementById(obsId);
    const toggleIcon = document.getElementById(`${obsId}-toggle`);
    
    if (detailsDiv.classList.contains('hidden')) {
        detailsDiv.classList.remove('hidden');
        toggleIcon.textContent = '▲';
    } else {
        detailsDiv.classList.add('hidden');
        toggleIcon.textContent = '▼';
    }
}

// Execute query
async function executeQuery() {
    const query = document.getElementById('queryInput').value.trim();
    if (!query) return;
    
    const resultsDiv = document.getElementById('queryResults');
    resultsDiv.innerHTML = '<p class="text-gray-500">Querying...</p>';
    
    try {
        const response = await fetch('/api/query', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: query })
        });
        const data = await response.json();
        
        let html = '<div class="space-y-4">';
        
        // Show which memory types were searched
        html += `
            <div class="text-sm text-gray-600">
                Searched: ${data.memory_types_queried.join(', ')}
            </div>
        `;
        
        // Show results for each memory type
        Object.entries(data.results).forEach(([memType, memData]) => {
            html += `<div class="border rounded p-4">`;
            html += `<h4 class="font-bold text-lg mb-2">${memType.toUpperCase()}</h4>`;
            
            if (memData.observations && memData.observations.length > 0) {
                html += `<div class="mb-2"><strong>Observations:</strong> ${memData.observations.length}</div>`;
            }
            if (memData.events && memData.events.length > 0) {
                html += `<div class="mb-2"><strong>Events:</strong> ${memData.events.length}</div>`;
            }
            if (memData.entities && memData.entities.length > 0) {
                html += `<div class="mb-2"><strong>Entities:</strong> ${memData.entities.length}</div>`;
            }
            
            html += `</div>`;
        });
        
        html += '</div>';
        resultsDiv.innerHTML = html;
        
    } catch (error) {
        console.error('Error querying:', error);
        resultsDiv.innerHTML = '<p class="text-red-500">Error executing query</p>';
    }
}

// Load evidence objects
async function loadEvidence() {
    try {
        const typeFilter = document.getElementById('evidenceTypeFilter').value;
        const url = typeFilter ? `/api/evidence?type=${typeFilter}&limit=50` : '/api/evidence?limit=50';
        
        const response = await fetch(url);
        const data = await response.json();
        
        const evidenceDiv = document.getElementById('evidenceList');
        
        if (data.evidence.length === 0) {
            evidenceDiv.innerHTML = '<p class="text-gray-500">No evidence objects found</p>';
            return;
        }
        
        let html = '<div class="space-y-3">';
        data.evidence.forEach((ev, idx) => {
            const evId = `ev-${idx}`;
            const timestamp = new Date(ev.t * 1000).toLocaleString();
            
            html += `
                <div class="border rounded p-3 hover:bg-gray-50">
                    <div class="flex justify-between items-start mb-2 cursor-pointer" onclick="toggleEvidence('${evId}')">
                        <div>
                            <span class="inline-block px-2 py-1 text-xs rounded bg-yellow-100 text-yellow-800 font-semibold">
                                ${ev.type}
                            </span>
                            <span class="ml-2 text-sm font-medium">${ev.content_text ? ev.content_text.substring(0, 60) + '...' : 'No text'}</span>
                        </div>
                        <span class="text-xs text-blue-600" id="${evId}-toggle">▼</span>
                    </div>
                    
                    <div id="${evId}" class="hidden space-y-2">
                        <div class="bg-gray-50 p-2 rounded">
                            <div class="text-xs font-semibold text-gray-700">Content:</div>
                            <div class="text-xs text-gray-800 whitespace-pre-wrap">${ev.content_text || 'No text content'}</div>
                        </div>
                        
                        ${ev.content_json ? `
                            <div class="bg-purple-50 p-2 rounded">
                                <div class="text-xs font-semibold text-purple-800">Structured Data:</div>
                                <pre class="text-xs text-purple-900 overflow-x-auto">${JSON.stringify(ev.content_json, null, 2)}</pre>
                            </div>
                        ` : ''}
                        
                        <div class="bg-blue-50 p-2 rounded">
                            <div class="text-xs font-semibold text-blue-700">Metadata:</div>
                            <div class="text-xs text-blue-900">
                                <div>Evidence ID: ${ev.evidence_id}</div>
                                <div>Timestamp: ${timestamp}</div>
                                ${ev.source_observation_id ? `<div>Source Observation: ${ev.source_observation_id}</div>` : ''}
                            </div>
                        </div>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        
        evidenceDiv.innerHTML = html;
    } catch (error) {
        console.error('Error loading evidence:', error);
    }
}

// Toggle evidence details
function toggleEvidence(evId) {
    const detailsDiv = document.getElementById(evId);
    const toggleIcon = document.getElementById(`${evId}-toggle`);
    
    if (detailsDiv.classList.contains('hidden')) {
        detailsDiv.classList.remove('hidden');
        toggleIcon.textContent = '▲';
    } else {
        detailsDiv.classList.add('hidden');
        toggleIcon.textContent = '▼';
    }
}

// Load blobs
async function loadBlobs() {
    try {
        const typeFilter = document.getElementById('blobTypeFilter').value;
        const url = typeFilter ? `/api/blobs?type=${typeFilter}&limit=50` : '/api/blobs?limit=50';
        
        const response = await fetch(url);
        const data = await response.json();
        
        const blobsDiv = document.getElementById('blobsList');
        
        if (data.blobs.length === 0) {
            blobsDiv.innerHTML = '<p class="text-gray-500">No blobs found</p>';
            return;
        }
        
        let html = '<div class="space-y-3">';
        data.blobs.forEach((blob, idx) => {
            const blobId = `blob-${idx}`;
            const created = new Date(blob.created_at).toLocaleString();
            const sizeKB = blob.size ? (blob.size / 1024).toFixed(2) : 'N/A';
            
            html += `
                <div class="border rounded p-3 hover:bg-gray-50">
                    <div class="flex justify-between items-start mb-2 cursor-pointer" onclick="toggleBlob('${blobId}')">
                        <div>
                            <span class="inline-block px-2 py-1 text-xs rounded bg-red-100 text-red-800 font-semibold">
                                ${blob.type}
                            </span>
                            <span class="ml-2 text-sm font-medium">${blob.uri.split('/').pop()}</span>
                        </div>
                        <span class="text-xs text-blue-600" id="${blobId}-toggle">▼</span>
                    </div>
                    
                    <div id="${blobId}" class="hidden space-y-2">
                        <div class="bg-gray-50 p-2 rounded">
                            <div class="text-xs font-semibold text-gray-700">URI:</div>
                            <div class="text-xs text-gray-800 break-all">${blob.uri}</div>
                        </div>
                        
                        <div class="bg-blue-50 p-2 rounded">
                            <div class="text-xs font-semibold text-blue-700">Metadata:</div>
                            <div class="text-xs text-blue-900">
                                <div>Blob ID: ${blob.blob_id}</div>
                                <div>Size: ${sizeKB} KB</div>
                                <div>Created: ${created}</div>
                                ${blob.hash ? `<div>Hash: ${blob.hash.substring(0, 16)}...</div>` : ''}
                            </div>
                        </div>
                        
                        ${blob.metadata_json ? `
                            <div class="bg-purple-50 p-2 rounded">
                                <div class="text-xs font-semibold text-purple-800">Additional Metadata:</div>
                                <pre class="text-xs text-purple-900 overflow-x-auto">${JSON.stringify(blob.metadata_json, null, 2)}</pre>
                            </div>
                        ` : ''}
                    </div>
                </div>
            `;
        });
        html += '</div>';
        
        blobsDiv.innerHTML = html;
    } catch (error) {
        console.error('Error loading blobs:', error);
    }
}

// Toggle blob details
function toggleBlob(blobId) {
    const detailsDiv = document.getElementById(blobId);
    const toggleIcon = document.getElementById(`${blobId}-toggle`);
    
    if (detailsDiv.classList.contains('hidden')) {
        detailsDiv.classList.remove('hidden');
        toggleIcon.textContent = '▲';
    } else {
        detailsDiv.classList.add('hidden');
        toggleIcon.textContent = '▼';
    }
}

// Load aliases
async function loadAliases() {
    try {
        const response = await fetch('/api/aliases');
        const data = await response.json();
        
        const aliasesDiv = document.getElementById('aliasesList');
        
        if (data.aliases.length === 0) {
            aliasesDiv.innerHTML = '<p class="text-gray-500">No aliases found</p>';
            return;
        }
        
        // Group aliases by entity
        const byEntity = {};
        data.aliases.forEach(alias => {
            const entityId = alias.entity_node_id;
            if (!byEntity[entityId]) {
                byEntity[entityId] = {
                    title: alias.entity_title,
                    aliases: []
                };
            }
            byEntity[entityId].aliases.push(alias);
        });
        
        let html = '<div class="space-y-4">';
        Object.entries(byEntity).forEach(([entityId, entityData]) => {
            html += `
                <div class="border-l-4 border-indigo-500 pl-4 py-2">
                    <div class="font-bold text-sm mb-2">
                        ${entityData.title} 
                        <span class="text-xs text-gray-500">(Entity #${entityId})</span>
                    </div>
                    <div class="space-y-1">
            `;
            
            entityData.aliases.forEach(alias => {
                const firstSeen = alias.first_seen_at ? new Date(alias.first_seen_at * 1000).toLocaleDateString() : 'N/A';
                const lastSeen = alias.last_seen_at ? new Date(alias.last_seen_at * 1000).toLocaleDateString() : 'N/A';
                
                html += `
                    <div class="bg-gray-50 p-2 rounded">
                        <div class="flex items-center gap-2">
                            <span class="font-mono text-sm">${alias.alias_text}</span>
                            ${alias.alias_type ? `<span class="text-xs px-2 py-0.5 rounded bg-indigo-100 text-indigo-800">${alias.alias_type}</span>` : ''}
                        </div>
                        <div class="text-xs text-gray-600 mt-1">
                            First: ${firstSeen} | Last: ${lastSeen}
                        </div>
                    </div>
                `;
            });
            
            html += '</div></div>';
        });
        html += '</div>';
        
        aliasesDiv.innerHTML = html;
    } catch (error) {
        console.error('Error loading aliases:', error);
    }
}

// Load evidence links
async function loadEvidenceLinks() {
    try {
        const response = await fetch('/api/evidence_links?limit=100');
        const data = await response.json();
        
        const linksDiv = document.getElementById('evidenceLinksList');
        
        if (data.evidence_links.length === 0) {
            linksDiv.innerHTML = '<p class="text-gray-500">No evidence links found</p>';
            return;
        }
        
        let html = '<div class="space-y-2">';
        data.evidence_links.forEach((link, idx) => {
            html += `
                <div class="border rounded p-3 bg-gray-50">
                    <div class="flex items-start gap-3">
            `;
            
            // Show what's linked
            if (link.node_id) {
                html += `
                    <div class="flex-1">
                        <div class="text-xs font-semibold text-green-700">Node:</div>
                        <div class="text-sm">${link.node_title || 'Unknown'} <span class="text-xs text-gray-500">(${link.node_type})</span></div>
                    </div>
                `;
            }
            
            if (link.observation_id) {
                html += `
                    <div class="flex-1">
                        <div class="text-xs font-semibold text-blue-700">Observation:</div>
                        <div class="text-sm">${link.mini_summary || `#${link.observation_id}`}</div>
                    </div>
                `;
            }
            
            if (link.evidence_id) {
                html += `
                    <div class="flex-1">
                        <div class="text-xs font-semibold text-yellow-700">Evidence:</div>
                        <div class="text-sm">${link.evidence_type || 'Unknown'}: ${link.content_text ? link.content_text.substring(0, 40) + '...' : 'No text'}</div>
                    </div>
                `;
            }
            
            html += `
                        <div class="text-xs text-gray-500">
                            Weight: ${link.weight.toFixed(2)}
                        </div>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        
        linksDiv.innerHTML = html;
    } catch (error) {
        console.error('Error loading evidence links:', error);
    }
}

// Tab switching
document.addEventListener('DOMContentLoaded', () => {
    // Initialize graph
    initGraph();
    
    // Load patterns initially
    loadPatterns();
    
    // Tab functionality
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tabName = btn.dataset.tab;
            
            // Update button styles
            document.querySelectorAll('.tab-btn').forEach(b => {
                b.classList.remove('active', 'border-blue-600', 'text-blue-600');
                b.classList.add('border-transparent', 'text-gray-500');
            });
            btn.classList.add('active', 'border-blue-600', 'text-blue-600');
            btn.classList.remove('border-transparent', 'text-gray-500');
            
            // Show/hide content
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.add('hidden');
            });
            document.getElementById(`${tabName}-tab`).classList.remove('hidden');
            
            // Load data for the tab
            if (tabName === 'patterns') {
                loadPatterns();
            } else if (tabName === 'observations') {
                loadObservations();
            } else if (tabName === 'evidence') {
                loadEvidence();
            } else if (tabName === 'blobs') {
                loadBlobs();
            } else if (tabName === 'aliases') {
                loadAliases();
            } else if (tabName === 'links') {
                loadEvidenceLinks();
            }
        });
    });
});

