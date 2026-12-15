def scrub_event(event, hint):
    """Remove common request and user fields before sending an error."""
    for key in ('user', 'request', 'breadcrumbs', 'extra'):
        event.pop(key, None)
    return event
