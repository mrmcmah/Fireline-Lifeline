# Starts bridge
from bridge.meshtastic_client import start_meshtastic
from bridge.database import update_node, get_node
from bridge.cot import create_cot_event
from bridge.tak_client import update_tak


def handle_node_update(node_info):
    # Validate incoming information
    if node_info is None:
        return
    else:   
        # Update database
        node_id = node_info.get("node")
        if update_node(node_id, node_info):
            #Retrieve combined node state
            ret_node = get_node(node_id)
            # Generate CoT
            cot_event = create_cot_event(ret_node)
            # Send CoT
            if cot_event is not None:
                update_tak(cot_event)


def main():
    interface = start_meshtastic(handle_node_update)

    try:
        input("Listening for firefighter packets...\n")
    finally:
        interface.close()

if __name__ == "__main__":
    main()