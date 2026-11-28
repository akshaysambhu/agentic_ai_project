import queue

# Dictionary mapping conversation_id to a list of Queue objects
# Example: {5: [queue_1, queue_2], 24: [queue_3], 25: [queue_1]}
subscribers = {}


def subscribe(conversation_id):
    """
    Create an empty queue for a browser tab listening to conversation_id.
    """
    q = queue.Queue()  # create an empty queue for this browser tab

    if conversation_id not in subscribers:
        subscribers[conversation_id] = []

    subscribers[conversation_id].append(q)
    return q


def unsubscribe(conversation_id, q):
    """
    Remove the queue when the browser tab closes or disconnects.
    """
    if conversation_id in subscribers:
        if q in subscribers[conversation_id]:
            subscribers[conversation_id].remove(q)
        if not subscribers[conversation_id]:
            del subscribers[conversation_id]


def publish(conversation_id, event):
    """
    Broadcast an event to all subscriber queues listening to conversation_id.
    """
    if conversation_id in subscribers:
        for q in subscribers[conversation_id]:
            q.put(event)
