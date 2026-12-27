from pagerbbs import terminal
from pagerbbs.server import AuthLimiter
from pagerbbs.transport.base import MAX_PENDING_KEYS, BaseTerminal


def test_strip_pipes_neutralizes_color_injection():
    assert terminal.strip_pipes("|04red|07 text") == "red text"
    assert terminal.strip_pipes("plain") == "plain"
    # a malicious chat/board post can't recolor other screens
    assert "|" not in terminal.strip_pipes("|16|12gotcha")[1:]  # codes gone


def test_auth_limiter_blocks_after_threshold_and_resets():
    lim = AuthLimiter(attempts=3, window=100, block=100)
    ip = "1.2.3.4"
    assert not lim.blocked(ip)
    lim.record_failure(ip)
    lim.record_failure(ip)
    assert not lim.blocked(ip)
    lim.record_failure(ip)          # third failure trips the block
    assert lim.blocked(ip)
    lim.reset(ip)                    # a successful login clears it
    assert not lim.blocked(ip)


class _Term(BaseTerminal):
    async def _send(self, data):  # pragma: no cover
        pass

    async def _close(self):  # pragma: no cover
        pass


def test_input_flood_is_capped():
    t = _Term("127.0.0.1")
    t.feed_bytes(b"a" * (MAX_PENDING_KEYS * 3))
    # excess keystrokes are dropped rather than growing memory without bound
    assert t._keyq.qsize() <= MAX_PENDING_KEYS
