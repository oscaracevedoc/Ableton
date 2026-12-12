# AbletonMCP Remote Script + LiveRig extension.
#
# _upstream.py is the unmodified AbletonMCP Remote Script v1.9.0
# (https://github.com/ahujasid/ableton-mcp, MIT licence, see LICENSE.upstream).
# It is the version the current `ableton-mcp` MCP server expects, which brings
# back search_browser, create_locator, get_tracks_overview and the rest.
#
# liverig_ext.py adds the rig_* commands the LiveRig daemon uses (fast mixer
# writes, tempo-locked sequences for the drop macro and scene crossfades, state
# polling for the dashboard/setlist). The handshake still reports v1.9.0, so the
# MCP server keeps working unchanged; the extra commands are listed as extra
# capabilities.
from __future__ import absolute_import, print_function, unicode_literals

from . import _upstream
from .liverig_ext import LiveRigMixin, register

register(_upstream)


class AbletonMCP(LiveRigMixin, _upstream.AbletonMCP):
    """AbletonMCP v1.9.0 with the LiveRig command set."""


def create_instance(c_instance):
    return AbletonMCP(c_instance)
