import gi
gi.require_version('Gst', '1.0')
gi.require_version('GstRtspServer', '1.0')
from gi.repository import Gst, GstRtspServer, GLib


class AudioStream(GstRtspServer.RTSPMediaFactory):
    def __init__(self, **properties):
        super(AudioStream, self).__init__(**properties)
        
    def do_create_element(self, url):
        print('create element')
        self.pipeline = Gst.parse_launch(
            # 'audiotestsrc freq=200 ! audiochannelmix left-to-left=0 ! audiomixer name=mix ! audioconvert ! opusenc ! rtpopuspay name=pay0 pt=97 audiotestsrc freq=500 ! audiochannelmix right-to-right=0 ! mix.'
            # 'alsasrc device="hw:0" ! audiochannelmix left-to-left=0 ! audiomixer name=mix ! audioconvert ! opusenc ! rtpopuspay name=pay0 pt=97 alsasrc device="hw:1" ! audiochannelmix right-to-right=0 ! mix.'
            'audiotestsrc freq=300 ! audioconvert ! opusenc ! rtpopuspay name=pay0 pt=97'
        )
        self.pipeline.set_state(Gst.State.PLAYING)
        return self.pipeline


Gst.debug_set_active(True)
Gst.debug_set_default_threshold(3)
Gst.init(None)

server = GstRtspServer.RTSPServer.new()
server.props.service = '8554'
factory = AudioStream()
factory.set_shared(True)
server.get_mount_points().add_factory("/audio", factory)
server.attach(None)

loop = GLib.MainLoop()
loop.run()