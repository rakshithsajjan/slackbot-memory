"""
LLM handler with tool calling.
Uses OpenAI function calling to decide which memory tools to use.
"""

from openai import OpenAI
import json
from typing import Dict, Any
import os
from . import tools

# OpenAI client - initialized lazily to allow .env loading
_client = None

def _get_client():
    """Get or create OpenAI client."""
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _client

# Tool definitions for OpenAI
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "retrieve_tasks",
            "description": "Get tasks and commitments for a user. Use this when asked about tasks, todos, or what someone needs to do.",
            "parameters": {
                "type": "object",
                "properties": {
                    "user_name": {
                        "type": "string",
                        "description": "Name of the user (e.g., 'Alice', '@bob'). Leave null to get all tasks."
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_episodic_memory",
            "description": "Search for what happened at a specific time or around an event. Use for temporal queries like 'what did we do last week'.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query (can be empty for pure time-based search)"
                    },
                    "time_range": {
                        "type": "string",
                        "description": "Human-readable time range like 'last week', 'yesterday', 'this month'"
                    },
                    "channel": {
                        "type": "string",
                        "description": "Optional channel name to filter results"
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_semantic_memory",
            "description": "Search for facts about entities, people, projects, topics. Use for 'who is X' or 'tell me about Y' queries.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query"
                    },
                    "entity_name": {
                        "type": "string",
                        "description": "Optional specific entity name to focus on"
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_messages",
            "description": "Full-text search for messages. Use when user wants to find specific messages or discussions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search term"
                    },
                    "channel": {
                        "type": "string",
                        "description": "Optional channel name filter"
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_entity_relationships",
            "description": "Get relationships for an entity (who works with whom, etc.). Use for queries about connections between people or projects.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity_name": {
                        "type": "string",
                        "description": "Name of person or project"
                    }
                },
                "required": ["entity_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_statistics",
            "description": "Get memory database statistics. Use when asked about 'stats' or general information about the bot's memory.",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    }
]


def handle_query(query: str, user_id: str, channel_id: str) -> str:
    """
    Handle a user query using LLM with tool calling.
    
    Args:
        query: User's question
        user_id: Slack user ID (for context)
        channel_id: Slack channel ID (for context)
    
    Returns:
        Formatted response string
    
    Flow:
        1. Send query to LLM with tool definitions
        2. LLM decides which tool(s) to call
        3. Execute tool calls
        4. Send results back to LLM
        5. LLM formats final answer
        6. Return to user
    """
    messages = [
        {
            "role": "system",
            "content": "You are a helpful Slack bot with access to the workspace's message history and memory. Use the provided tools to answer questions accurately. Always cite sources when possible."
        },
        {
            "role": "user",
            "content": query
        }
    ]
    
    # Initial LLM call
    client = _get_client()
    response = client.chat.completions.create(
        model="gpt-5-mini",
        messages=messages,
        tools=TOOLS,
        tool_choice="auto"
    )
    
    response_message = response.choices[0].message
    
    # Check if LLM wants to call tools
    if response_message.tool_calls:
        # Add assistant's response to messages
        messages.append(response_message)
        
        # Execute each tool call
        for tool_call in response_message.tool_calls:
            function_name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)
            
            print(f"LLM calling: {function_name}({arguments})")
            
            # Call the actual tool function
            result = execute_tool(function_name, arguments)
            
            # Add tool result to messages
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "name": function_name,
                "content": json.dumps(result, default=str)  # default=str for non-serializable types
            })
        
        # Get final response from LLM
        final_response = client.chat.completions.create(
            model="gpt-5-mini",
            messages=messages
        )
        
        return final_response.choices[0].message.content
    else:
        # No tool calls needed, return direct response
        return response_message.content


def execute_tool(function_name: str, arguments: Dict[str, Any]) -> Any:
    """
    Execute a tool function by name.
    
    Args:
        function_name: Name of the tool function
        arguments: Dictionary of arguments
    
    Returns:
        Tool execution result
    """
    # Map function names to actual functions
    tool_map = {
        "retrieve_tasks": tools.retrieve_tasks,
        "search_episodic_memory": tools.search_episodic_memory,
        "search_semantic_memory": tools.search_semantic_memory,
        "search_messages": tools.search_messages,
        "get_entity_relationships": tools.get_entity_relationships,
        "get_statistics": tools.get_statistics
    }
    
    if function_name not in tool_map:
        return {"error": f"Unknown tool: {function_name}"}
    
    try:
        return tool_map[function_name](**arguments)
    except Exception as e:
        return {"error": str(e)}
