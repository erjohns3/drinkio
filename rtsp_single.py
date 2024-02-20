import gi
gi.require_version('Gst', '1.0')
gi.require_version('GstRtspServer', '1.0')
from gi.repository import Gst, GstRtspServer, GLib


class AudioStream(GstRtspServer.RTSPMediaFactory):
    def __init__(self, **properties):
        super(AudioStream, self).__init__(**properties)
        self.pipeline = Gst.parse_launch(
            # "videotestsrc ! x264enc ! rtph264pay name=pay0 pt=96"
            "audiotestsrc freq=200 ! audiochannelmix left-to-left=0 ! audiomixer name=mix ! audioconvert ! opusenc ! rtpopuspay name=pay0 pt=97 audiotestsrc freq=500 ! audiochannelmix right-to-right=0 ! mix."
            # "audiotestsrc ! opusenc ! rtpopuspay name=pay0 pt=97"
        )
        self.pipeline.set_state(Gst.State.PLAYING)
        
    def do_create_element(self, url):
        print('create element')
        return self.pipeline

class GstServer():
    def __init__(self):
        self.server = GstRtspServer.RTSPServer.new()
        self.server.props.service = '8554'
        self.factory = AudioStream()
        self.factory.set_shared(True)
        self.server.get_mount_points().add_factory("/audio", self.factory)
        self.server.attach(None)

        self.server.connect("client-connected", self.on_client_connected)

        self.clients = set()

    def on_client_connected(self, server, session):
        print("Client connected")
        session.connect("closed", self.on_session_closed)
        # if not self.clients:
        #     self.factory.pipeline.set_state(Gst.State.PLAYING)
        self.clients.add(session)

    def on_session_closed(self, session):
        print("Session closed")
        self.clients.remove(session)
        # if not self.clients:
        #     self.factory.pipeline.set_state(Gst.State.PAUSED)

    def run(self):
        loop = GLib.MainLoop()
        loop.run()

if __name__ == '__main__':
    Gst.debug_set_active(True)
    Gst.debug_set_default_threshold(3)
    Gst.init(None)
    server = GstServer()
    server.run()
