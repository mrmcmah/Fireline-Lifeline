"""
database.py

Combine and retrieve position/telemetry of each node

"""

nodes = {}

def update_node(node_id, data):
    # Merge new packet info into one node state
    if node_id not in nodes:
        nodes[node_id] = data.copy()
        return True

    if any(nodes[node_id].get(key) != value for key, value in data.items()):
        nodes[node_id].update(data)
        return True
    return False


def get_node(node_id):
    # Retrieve combined node state
    return nodes.get(node_id)