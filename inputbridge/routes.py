"""The controller observes focus. Only directly paired neighbours exchange files."""
from .files import TransferError

EDGES = {(-1, 0): 'left', (1, 0): 'right', (0, -1): 'up', (0, 1): 'down'}
ROUTE_COMMANDS = {'route-arm', 'route-cross', 'route-up', 'route-return', 'route-return-up', 'route-cancel'}


def neighbours(layout, local, paired):
    x, y = layout['positions'][local]
    return {EDGES[delta]: peer for peer, (px, py) in layout['positions'].items()
            if peer in paired and (delta := (px-x, py-y)) in EDGES}


def edge_target(edges, side):
    if side is None and len(edges) == 1:
        return next(iter(edges.values()))
    return edges.get(side) if isinstance(side, str) else None


def route_event(layout, local, peers, sender, action, data, outgoing):
    """Validate control-only messages against the running layout, never a pending draft."""
    if not layout or action not in ROUTE_COMMANDS:
        raise TransferError('多屏拖放不可用')
    host = layout['controller_id']
    target = data.get('target')
    source = sender if action == 'route-arm' else local
    if (not isinstance(target, str) or host in (target, source) or source not in layout['positions']
            or target not in neighbours(layout, source, peers).values()):
        raise TransferError('屏幕不相邻或未配对')
    if action == 'route-arm':
        if local != host:
            raise TransferError('只有主控可协调拖放')
    elif (sender != host or not outgoing or outgoing['peer'] != target
          or outgoing.get('controller') != host):
        raise TransferError('拖放会话不匹配')
    return dict(drag_id=data['id'], peer_id=sender, target=target)
