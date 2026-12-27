"""AVFoundation's recordings and players.

A file is read and decoded by recordings.py, its sound is played by audio.py. Time passes here: players tell their observers of it, and of
the end. For what cannot be read, and for addresses in the net, there is the error macOS gives for a format it does not know: programs see
that in the item's status and show what they show then."""

from __future__ import annotations

import math
import struct
from typing import Dict, List, Optional

from . import appkit
from .appkit_extras import bag_value
from .dispatch import later
from .foundation import fill_error, from_python, new_array, new_string, post_notification, py_str
from .foundation_extras import SCALARS_OF
from .foundation_collections import _cls_new, _new
from .libsystem import libc
from .objc import KNOWN_STRING_CONSTANTS, Runtime, _R, block_types, call_block, host_class
from .pixelbuffers import ROUNDED, VALID, Time, give_time, read_time
from .recordings import Pictures, Recording, Track, read_recording, still

for _name, _super in (("AVAsset", "NSObject"), ("AVURLAsset", "AVAsset"), ("AVComposition", "AVAsset"), ("AVMutableComposition", "AVComposition"),
                      ("AVAssetTrack", "NSObject"), ("AVMetadataItem", "NSObject"), ("AVPlayerItem", "NSObject"), ("AVPlayer", "NSObject"),
                      ("AVQueuePlayer", "AVPlayer"), ("AVPlayerLooper", "NSObject"), ("AVPlayerLayer", "CALayer"), ("AVPlayerView", "NSView"),
                      ("AVAssetReader", "NSObject"), ("AVAssetReaderOutput", "NSObject"), ("AVAssetReaderTrackOutput", "AVAssetReaderOutput"),
                      ("AVAssetWriter", "NSObject"), ("AVAssetWriterInput", "NSObject"), ("AVAssetWriterInputPixelBufferAdaptor", "NSObject"),
                      ("AVAssetImageGenerator", "NSObject"), ("AVCaptureDevice", "NSObject"), ("AVCaptureDeviceDiscoverySession", "NSObject"),
                      ("AVCaptureInput", "NSObject"), ("AVCaptureDeviceInput", "AVCaptureInput"), ("AVCaptureOutput", "NSObject"),
                      ("AVCaptureVideoDataOutput", "AVCaptureOutput"), ("AVCaptureAudioDataOutput", "AVCaptureOutput"),
                      ("AVCapturePhotoOutput", "AVCaptureOutput"), ("AVCaptureSession", "NSObject"), ("AVCaptureVideoPreviewLayer", "CALayer")):
    host_class(_name, _super)
KNOWN_STRING_CONSTANTS.update({"_AVFoundationErrorDomain": "AVFoundationErrorDomain", "_AVLayerVideoGravityResizeAspect": "AVLayerVideoGravityResizeAspect",
                               "_AVMediaTypeVideo": "vide", "_AVMediaTypeAudio": "soun", "_AVMediaTypeText": "text", "_AVFileTypeMPEG4": "public.mpeg-4",
                               "_AVFileTypeQuickTimeMovie": "com.apple.quicktime-movie",
                               **{f"_AVPlayerItem{n}Notification": f"AVPlayerItem{n}Notification" for n in (
                                   "DidPlayToEndTime", "FailedToPlayToEndTime", "TimeJumped", "PlaybackStalled")}})
UNREADABLE = -11828                                       # AVErrorFileFormatNotRecognized
LOADED, FAILED = 2, 3


def _error(R: Runtime) -> int:
    if "video-error" not in R.data_cells:
        err = R.alloc(R.host("NSError"))
        R.data_cells["video-error"] = fill_error(R, err, new_string(R, "AVFoundationErrorDomain"), UNREADABLE,
                                                 from_python(R, {"NSLocalizedDescription": "This media format is not supported."}))
    return R.data_cells["video-error"]


def _bag(R: Runtime, obj: int) -> dict:
    return R.state.setdefault(("props", obj), {})


def _change(R: Runtime, obj: int, key: str, value: int, number: float = 0.0) -> None:
    """Set something a program may watch."""
    text = new_string(R, key)
    R.send(obj, "willChangeValueForKey:", text)
    _bag(R, obj)[key] = (value, number)
    R.send(obj, "didChangeValueForKey:", text)


def _give_time(R: Runtime, t: Time) -> None:
    give_time(R.m.libc, t)


def kept(cls: str, **defaults) -> None:
    """Properties of a class that keep what they are given: name=default, a number or "@" for an object."""
    for name, default in defaults.items():
        if default != "@":
            SCALARS_OF[(cls, name)] = "q"

        def read(R, obj, sel, k=name, d=default):
            R.ret(bag_value(R, obj, k, 0 if d == "@" else int(d)))

        def write(R, obj, sel, k=name, d=default):
            v = R.x(2)
            _bag(R, obj)[k] = ((R.send(v, "retain") if v else 0) if d == "@" else v, 0.0)
        _new(cls, name, "is" + name[0].upper() + name[1:])(read)
        _new(cls, f"set{name[0].upper()}{name[1:]}:")(write)


def kept_float(cls: str, **defaults) -> None:
    for name, default in defaults.items():
        SCALARS_OF[(cls, name)] = "f"

        def read(R, obj, sel, k=name, d=default):
            R.ret_f(_bag(R, obj).get(k, (0, d))[1])

        def write(R, obj, sel, k=name):
            _bag(R, obj)[k] = (0, R.f(0))
        _new(cls, name)(read)
        _new(cls, f"set{name[0].upper()}{name[1:]}:")(write)


SCALARS_OF.update({(c, name): t for c, names in {
    "AVPlayer": {"status": "q", "timeControlStatus": "q", "rate": "f"}, "AVPlayerLooper": {"status": "q", "loopCount": "q"},
    "AVPlayerItem": {"status": "q", "playbackLikelyToKeepUp": "B", "isPlaybackLikelyToKeepUp": "B", "isPlaybackBufferEmpty": "B",
                     "isPlaybackBufferFull": "B"},
    "AVPlayerLayer": {"isReadyForDisplay": "B", "readyForDisplay": "B", "videoRect": "{{dd}{dd}}"}, "AVPlayerView": {"videoBounds": "{{dd}{dd}}"},
}.items() for name, t in names.items()})


SCALARS_OF.update({(c, name): "{CMTime=qiIq}" for c, names in {
    "AVAsset": "duration", "AVAssetTrack": "minFrameDuration", "AVPlayer": "currentTime", "AVPlayerItem": "duration currentTime forwardPlaybackEndTime reversePlaybackEndTime",
}.items() for name in names.split()})
SCALARS_OF.update({("AVPlayerItem", "presentationSize"): "{dd}", ("AVAssetTrack", "naturalSize"): "{dd}", ("AVAsset", "naturalSize"): "{dd}",
                   ("AVAssetTrack", "preferredTransform"): "{CGAffineTransform=dddddd}", ("AVAsset", "preferredTransform"): "{CGAffineTransform=dddddd}",
                   ("AVAssetTrack", "timeRange"): "{CMTimeRange={CMTime=qiIq}{CMTime=qiIq}}", ("AVAssetTrack", "nominalFrameRate"): "f",
                   ("AVAssetTrack", "estimatedDataRate"): "f", ("AVAssetTrack", "preferredVolume"): "f", ("AVAsset", "preferredRate"): "f",
                   ("AVAsset", "preferredVolume"): "f", ("AVAssetTrack", "trackID"): "i", ("AVAssetTrack", "naturalTimeScale"): "i"})


# ======================================================================= recordings

@_cls_new("AVAsset", "assetWithURL:")
def _asset(R, cls, sel):
    R.ret(R.send(R.send(R.host("AVURLAsset").addr, "alloc"), "initWithURL:options:", R.x(2), 0))


@_cls_new("AVURLAsset", "URLAssetWithURL:options:", "assetWithURL:")
def _url_asset(R, cls, sel):
    R.ret(R.send(R.send(cls, "alloc"), "initWithURL:options:", R.x(2), 0))


@_new("AVURLAsset", "initWithURL:options:")
def _asset_init(R, obj, sel):
    _bag(R, obj)["URL"] = (R.send(R.x(2), "retain") if R.x(2) else 0, 0.0)
    R.ret(obj)


@_new("AVURLAsset", "URL")
def _asset_url(R, obj, sel):
    R.ret(bag_value(R, obj, "URL"))


INDEFINITE, ZERO = Time(0, 0, 17), Time(0, 1, 1)


def recording_of(R: Runtime, asset: int) -> Optional[Recording]:
    """What is in the file an asset is about; None: nothing that can be read here."""
    if not asset:
        return None
    if ("recording", asset) not in R.state:
        from .foundation_extras import url_path

        url = bag_value(R, asset, "URL")
        there = url and R.send(url, "isFileURL")
        R.state[("recording", asset)] = read_recording(R.m.map_path(url_path(R, url))) if there else None
    return R.state[("recording", asset)]


def _of(R: Runtime, obj: int) -> Optional[Recording]:
    """The same for a player's item."""
    return recording_of(R, bag_value(R, obj, "asset")) if obj else None


def time_at(seconds: float, scale: int = 1_000_000_000) -> Time:
    value = round(seconds * scale)
    return Time(value, scale, VALID | (ROUNDED if value / scale != seconds else 0))


def _tracks(R: Runtime, asset: int) -> List[int]:
    if ("tracks", asset) not in R.state:
        found = R.state[("tracks", asset)] = []
        recording = recording_of(R, asset)
        for t in recording.tracks if recording is not None else ():
            obj = R.alloc(R.host("AVAssetTrack"))
            R.state[("track", obj)] = t
            _bag(R, obj)["asset"] = (asset, 0.0)
            found.append(obj)
    return R.state[("tracks", asset)]


def _track(R: Runtime, obj: int) -> Track:
    return R.state.get(("track", obj)) or Track(0, "", "", (0.0, 0.0), (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), 1, 0, 0.0, 0)


def _wanted(R: Runtime, obj: int, sel: str, what: int) -> List[int]:
    """The tracks of a media type; or of a characteristic: what is seen, what is heard."""
    kind = py_str(R, what)
    kinds = {"public.main-program-content": ("vide", "soun")}.get(
        kind, ("vide",) if "visual" in kind or "Visual" in kind else ("soun",) if "audible" in kind.lower() else (kind,))
    return [t for t in _tracks(R, obj) if _track(R, t).kind in kinds]


@_new("AVAsset", "tracks")
def _all_tracks(R, obj, sel):
    R.ret(new_array(R, _tracks(R, obj)))


@_new("AVAsset", "tracksWithMediaType:", "tracksWithMediaCharacteristic:")
def _some_tracks(R, obj, sel):
    R.ret(new_array(R, _wanted(R, obj, sel, R.x(2))))


@_new("AVAsset", "trackWithTrackID:")
def _track_by_number(R, obj, sel):
    R.ret(next((t for t in _tracks(R, obj) if _track(R, t).number == R.x(2) & 0xFFFFFFFF), 0))


@_new("AVAsset", "metadata", "commonMetadata", "availableMediaCharacteristicsWithMediaSelectionOptions", "availableChapterLocales",
      "metadataForFormat:", "availableMetadataFormats", "allMediaSelections", "trackGroups")
@_new("AVAssetTrack", "metadata", "commonMetadata", "availableMetadataFormats", "metadataForFormat:", "formatDescriptions", "segments",
      "availableTrackAssociationTypes")
def _nothing_in_it(R, obj, sel):
    R.ret(new_array(R, []))


@_new("AVAsset", "isPlayable", "playable", "isReadable", "readable", "isCompatibleWithAirPlayVideo", "providesPreciseDurationAndTiming")
def _playable(R, obj, sel):
    R.ret(int(recording_of(R, obj) is not None))


@_new("AVAsset", "isExportable", "exportable", "isComposable", "composable", "hasProtectedContent", "containsFragments", "canContainFragments")
def _asset_no(R, obj, sel):
    R.ret(0)


@_new("AVAsset", "preferredRate", "preferredVolume")
@_new("AVAssetTrack", "preferredVolume")
def _asset_one(R, obj, sel):
    R.ret_f(1.0)


@_new("AVAsset", "statusOfValueForKey:error:")
@_new("AVAssetTrack", "statusOfValueForKey:error:")
def _status_of(R, obj, sel):
    good = ("track", obj) in R.state or recording_of(R, obj) is not None
    if R.x(3):
        R.m.put_u64(R.x(3), 0 if good else _error(R))
    R.ret(LOADED if good else FAILED)


@_new("AVAsset", "loadValuesAsynchronouslyForKeys:completionHandler:")
@_new("AVAssetTrack", "loadValuesAsynchronouslyForKeys:completionHandler:")
def _load(R, obj, sel):
    if R.x(3):
        block = R.send(R.x(3), "copy")
        later(R, 0.0, lambda: call_block(R, block))


@_new("AVAsset", "loadTracksWithMediaType:completionHandler:", "loadTracksWithMediaCharacteristic:completionHandler:",
      "loadMediaSelectionGroupForMediaCharacteristic:completionHandler:")
def _load_some(R, obj, sel):
    block = R.send(R.x(3), "copy")
    if recording_of(R, obj) is None:
        return later(R, 0.0, lambda: call_block(R, block, 0, _error(R)))
    found = new_array(R, _wanted(R, obj, sel, R.x(2))) if sel.startswith("loadTracks") else 0
    later(R, 0.0, lambda: call_block(R, block, found, 0))


@_new("AVAsset", "cancelLoading")
def _cancel(R, obj, sel):
    pass


@_new("AVAsset", "duration")
def _asset_duration(R, obj, sel):
    recording = recording_of(R, obj)
    _give_time(R, Time(recording.length, recording.scale, VALID) if recording is not None else INDEFINITE)


@_new("AVAsset", "naturalSize")
def _asset_size(R, obj, sel):
    recording = recording_of(R, obj)
    track = recording.first("vide") if recording is not None else None
    R.ret_d(*(track.size if track is not None else (0.0, 0.0)))


@_new("AVAsset", "preferredTransform")
@_new("AVAssetTrack", "preferredTransform")
def _turned(R, obj, sel):
    recording = None if ("track", obj) in R.state else recording_of(R, obj)
    track = recording.first("vide") if recording is not None else _track(R, obj)
    R.m.write(R.x(8), struct.pack("<6d", *(track.turned if track is not None else (1.0, 0.0, 0.0, 1.0, 0.0, 0.0))))


@_new("AVAssetTrack", "mediaType")
def _track_kind(R, obj, sel):
    R.ret(new_string(R, _track(R, obj).kind))


@_new("AVAssetTrack", "naturalSize")
def _track_size(R, obj, sel):
    R.ret_d(*_track(R, obj).size)


@_new("AVAssetTrack", "nominalFrameRate", "estimatedDataRate")
def _track_rate(R, obj, sel):
    t = _track(R, obj)
    R.ret_f(t.rate if sel == "nominalFrameRate" else t.data * 8 * t.scale / t.length if t.length else 0.0)


@_new("AVAssetTrack", "minFrameDuration")
def _track_picture(R, obj, sel):
    rate = _track(R, obj).rate
    _give_time(R, time_at(1 / rate, 90000) if rate else Time())


@_new("AVAssetTrack", "timeRange")
def _track_range(R, obj, sel):
    t = _track(R, obj)
    R.m.write(R.x(8), struct.pack("<qiIqqiIq", *Time(0, t.scale, VALID), *Time(t.length, t.scale, VALID)))


@_new("AVAssetTrack", "trackID", "naturalTimeScale", "isEnabled", "isPlayable", "isDecodable", "isSelfContained", "totalSampleDataLength", "hasMediaCharacteristic:")
def _track_number(R, obj, sel):
    t = _track(R, obj)
    if sel == "hasMediaCharacteristic:":
        kind = py_str(R, R.x(2)).lower()
        return R.ret(int(t.kind == ("vide" if "visual" in kind else "soun" if "audible" in kind else "")))
    R.ret({"trackID": t.number, "naturalTimeScale": t.scale, "totalSampleDataLength": t.data}.get(sel, 1))


@_new("AVAssetTrack", "asset")
def _track_asset(R, obj, sel):
    R.ret(bag_value(R, obj, "asset"))


# ----------------------------------------------------------------------- single pictures

@_cls_new("AVAssetImageGenerator", "assetImageGeneratorWithAsset:")
def _generator(R, cls, sel):
    R.ret(R.send(R.send(cls, "alloc"), "initWithAsset:", R.x(2)))


@_new("AVAssetImageGenerator", "initWithAsset:")
def _generator_init(R, obj, sel):
    _bag(R, obj)["asset"] = (R.send(R.x(2), "retain") if R.x(2) else 0, 0.0)
    R.ret(obj)


@_new("AVAssetImageGenerator", "asset")
def _generator_asset(R, obj, sel):
    R.ret(bag_value(R, obj, "asset"))


@_new("AVAssetImageGenerator", "setMaximumSize:")
def _generator_most(R, obj, sel):
    R.state[("most", obj)] = R.d(0), R.d(1)


@_new("AVAssetImageGenerator", "maximumSize")
def _generator_size(R, obj, sel):
    R.ret_d(*R.state.get(("most", obj), (0.0, 0.0)))


@_new("AVAssetImageGenerator", "setRequestedTimeToleranceBefore:", "setRequestedTimeToleranceAfter:", "cancelAllCGImageGeneration")
def _generator_nothing(R, obj, sel):
    pass


def _picture(R: Runtime, generator: int, when: float) -> int:
    """A CGImage, or 0."""
    from .coregraphics_image import new_image

    recording = _of(R, generator)
    w, h = recording.size if recording is not None else (0.0, 0.0)
    if not w or not h:
        return 0
    most = R.state.get(("most", generator), (0.0, 0.0))
    k = min([1.0] + [m / side for m, side in zip(most, (w, h)) if m > 0])
    found = still(recording, when, max(1, round(max(w, h) * k)))
    return new_image(R, *found) if found is not None else 0


@_new("AVAssetImageGenerator", "copyCGImageAtTime:actualTime:error:")
def _generate(R, obj, sel):
    t, actual, err = read_time(R, R.x(2)), R.x(3), R.x(4)
    image = _picture(R, obj, t.seconds if t.numeric else 0.0)
    if actual:
        R.m.write(actual, struct.pack("<qiIq", *(t if image else Time())))
    if err:
        R.m.put_u64(err, 0 if image else _error(R))
    R.ret(image)


@_new("AVAssetImageGenerator", "generateCGImageAsynchronouslyForTime:completionHandler:")
def _generate_later(R, obj, sel):
    t, block = read_time(R, R.x(2)), R.send(R.x(3), "copy")

    def run():
        image = _picture(R, obj, t.seconds if t.numeric else 0.0)
        with_times(R, block, image, t if image else Time(), 0 if image else _error(R))
    later(R, 0.0, run)


@_new("AVAssetImageGenerator", "generateCGImagesAsynchronouslyForTimes:completionHandler:")
def _generate_many(R, obj, sel):
    from .foundation_collections import _items
    from .foundation_objects import value_bytes

    times, block = [Time(*struct.unpack("<qiIq", value_bytes(R, v)[:24].ljust(24, b"\0"))) for v in _items(R, R.x(2))], R.send(R.x(3), "copy")

    def run():
        for t in times:
            image = _picture(R, obj, t.seconds if t.numeric else 0.0)
            with_times(R, block, t, image, t if image else Time(), 0 if image else 1, 0 if image else _error(R))
    later(R, 0.0, run)


def with_times(R: Runtime, block: int, *args) -> None:
    """Calls a block some of whose arguments are times: these are passed by the address of a copy."""
    n = sum(isinstance(a, Time) for a in args)
    room = at = R.m.libc.malloc_(24 * n)
    words = []
    for a in args:
        if isinstance(a, Time):
            R.m.write(at, struct.pack("<qiIq", *a))
            a, at = at, at + 24
        words.append(a)
    R.m.call_method(R.m.u64(block + 16), (block, *words), (), block_types(R, block))
    R.m.libc.free_(room)


# ======================================================================= players

@_cls_new("AVPlayerItem", "playerItemWithURL:", "playerItemWithAsset:", "playerItemWithAsset:automaticallyLoadedAssetKeys:")
def _item(R, cls, sel):
    asset = R.send(R.host("AVURLAsset").addr, "URLAssetWithURL:options:", R.x(2), 0) if "URL" in sel else R.x(2)
    R.ret(R.send(R.send(cls, "alloc"), "initWithAsset:", asset))


@_new("AVPlayerItem", "initWithURL:", "initWithAsset:", "initWithAsset:automaticallyLoadedAssetKeys:")
def _item_init(R, obj, sel):
    asset = R.send(R.host("AVURLAsset").addr, "URLAssetWithURL:options:", R.x(2), 0) if "URL" in sel else R.x(2)
    _bag(R, obj)["asset"] = (R.send(asset, "retain") if asset else 0, 0.0)
    R.ret(obj)


@libc("$sSo12AVPlayerItemC12AVFoundationE5asset28automaticallyLoadedAssetKeysABSo7AVAssetC_SayAC22AVPartialAsyncPropertyCyAGGGtcfC")
def _item_in_swift(L):
    """AVPlayerItem(asset:automaticallyLoadedAssetKeys:)"""
    R = _R(L)
    L.ret(R.send(R.send(R.host("AVPlayerItem").addr, "alloc"), "initWithAsset:", L.arg(0)))


kept("AVPlayerItem", status=0, asset="@", error="@", playbackLikelyToKeepUp=0, playbackBufferEmpty=1, playbackBufferFull=0, audioTimePitchAlgorithm="@",
     canUseNetworkResourcesForLiveStreamingWhilePaused=0)


@_new("AVPlayerItem", "copy", "copyWithZone:")
def _item_copy(R, obj, sel):
    R.ret(R.send(R.send(R.host("AVPlayerItem").addr, "alloc"), "initWithAsset:", bag_value(R, obj, "asset")))


@_new("AVPlayerItem", "duration")
def _item_duration(R, obj, sel):
    recording = _of(R, obj) if bag_value(R, obj, "status") == 1 else None
    _give_time(R, Time(recording.length, recording.scale, VALID) if recording is not None else INDEFINITE)


@_new("AVPlayerItem", "currentTime")
@_new("AVPlayer", "currentTime")
def _current_time(R, obj, sel):
    p = playback(R, R.state.get(("player", obj), 0)) if R.is_kind(obj, "AVPlayerItem") else playback(R, obj)
    _give_time(R, time_at(p.time) if p is not None and p.item else ZERO)


@_new("AVPlayerItem", "forwardPlaybackEndTime", "reversePlaybackEndTime")
def _item_end(R, obj, sel):
    _give_time(R, R.state.get((sel, obj), Time()))


@_new("AVPlayerItem", "setForwardPlaybackEndTime:", "setReversePlaybackEndTime:")
def _item_set_end(R, obj, sel):
    R.state[(sel[3].lower() + sel[4:-1], obj)] = read_time(R, R.x(2))
    p = playback(R, R.state.get(("player", obj), 0))
    if p is not None:
        p.again()


@_new("AVPlayerItem", "presentationSize")
def _item_size(R, obj, sel):
    recording = _of(R, obj) if bag_value(R, obj, "status") == 1 else None
    R.ret_d(*(recording.size if recording is not None else (0.0, 0.0)))


@_new("AVPlayerItem", "loadedTimeRanges", "seekableTimeRanges")
def _item_ranges(R, obj, sel):
    recording = _of(R, obj) if bag_value(R, obj, "status") == 1 else None
    if recording is None:
        return R.ret(new_array(R, []))
    value = R.alloc(R.host("NSValue"))
    R.state[value] = ("bytes", struct.pack("<qiIqqiIq", 0, recording.scale, VALID, 0, recording.length, recording.scale, VALID, 0),
                      "{CMTimeRange={CMTime=qiIq}{CMTime=qiIq}}")
    R.ret(new_array(R, [value]))


@_new("AVPlayerItem", "tracks", "outputs")
def _item_nothing_in_it(R, obj, sel):
    R.ret(new_array(R, []))


@_new("AVPlayerItem", "addOutput:", "removeOutput:", "cancelPendingSeeks", "setPreferredForwardBufferDuration:", "selectMediaOption:inMediaSelectionGroup:")
def _item_nothing(R, obj, sel):
    pass


@_new("AVPlayerItem", "currentMediaSelection", "selectedMediaOptionInMediaSelectionGroup:")
def _no_selection(R, obj, sel):
    R.ret(0)


@_cls_new("AVPlayer", "playerWithURL:", "playerWithPlayerItem:")
def _player(R, cls, sel):
    R.ret(R.send(R.send(cls, "alloc"), "initWithURL:" if "URL" in sel else "initWithPlayerItem:", R.x(2)))


@_cls_new("AVQueuePlayer", "queuePlayerWithItems:")
def _queue_player(R, cls, sel):
    R.ret(R.send(R.send(cls, "alloc"), "initWithItems:", R.x(2)))


@_new("AVPlayer", "initWithURL:", "initWithPlayerItem:")
@_new("AVQueuePlayer", "initWithItems:")
def _player_init(R, obj, sel):
    item = R.x(2)
    if sel == "initWithURL:":
        item = R.send(R.host("AVPlayerItem").addr, "playerItemWithURL:", item)
    elif sel == "initWithItems:":
        items = [R.send(item, "objectAtIndex:", i) for i in range(R.send(item, "count"))] if item else []
        R.state[("queue", obj)] = [R.send(i, "retain") for i in items]
        item = items[0] if items else 0
    _take(R, obj, item)
    R.ret(obj)


class Playback:
    """What a player does: where it is in its item, how fast it goes, who wants to know."""

    def __init__(self, R: Runtime, player: int):
        self.R, self.player = R, player
        self.item, self.rate = 0, 0.0
        self.place, self.since = 0.0, None                 # where it stood, and since when time passes
        self.turn = 0
        self.observers: Dict[int, tuple] = {}              # token -> (seconds, block); or a list of moments
        self.sound = None
        self.pictures: Optional[Pictures] = None
        self.screens: List[int] = []                       # the layers and views that show it

    @property
    def ready(self) -> bool:
        return bool(self.item) and bag_value(self.R, self.item, "status") == 1

    @property
    def end(self) -> float:
        recording = _of(self.R, self.item) if self.ready else None
        limit = self.R.state.get(("forwardPlaybackEndTime", self.item))
        whole = recording.seconds if recording is not None else 0.0
        return min(whole, limit.seconds) if limit is not None and limit.numeric else whole

    @property
    def time(self) -> float:
        if self.since is None:
            return self.place
        return max(0.0, min(self.end, self.place + (self._now() - self.since) * self.rate))

    def _now(self) -> float:
        from .coreanimation import now

        return now(self.R)

    # -------------------------------------------------- what it plays
    def take(self, item: int) -> None:
        """An item to play: it is soon known whether it can be."""
        R = self.R
        self._halt(0.0)
        for thing in (self.sound, self.pictures):
            if thing is not None:
                thing.close()
        self.sound = self.pictures = None
        if self.item and R.state.get(("player", self.item)) == self.player:
            R.state.pop(("player", self.item), None)
        self.item = item
        if item:
            R.state[("player", item)] = self.player
        _change(R, self.player, "currentItem", R.send(item, "retain") if item else 0)
        if item:
            later(R, 0.0, lambda: self._known(item))

    def _known(self, item: int) -> None:
        R = self.R
        if bag_value(R, item, "status"):
            return self.again()
        recording = _of(R, item)
        if recording is None:
            _bag(R, item)["error"] = (_error(R), 0.0)
            return _change(R, item, "status", 2)           # AVPlayerItemStatusFailed
        _change(R, item, "status", 1)
        _bag(R, item).update(playbackBufferEmpty=(0, 0.0), playbackBufferFull=(1, 0.0))
        _change(R, item, "playbackLikelyToKeepUp", 1)
        if item == self.item:
            self.again()

    def again(self) -> None:
        """What it plays, or how far, has changed."""
        self._halt(self.time)
        self._go()
        self.show()

    # -------------------------------------------------- how
    def set_rate(self, rate: float) -> None:
        if rate == self.rate:
            return
        self._halt(self.time)
        self.rate = rate
        _change(self.R, self.player, "rate", 0, rate)
        if rate == self.rate:                              # (whom it told may have changed it again)
            self._go()
            self._tell()

    def _status(self) -> None:
        status = 0 if not self.rate else 2 if self.ready else 1                   # paused, playing, waiting
        if status != bag_value(self.R, self.player, "timeControlStatus"):
            _change(self.R, self.player, "timeControlStatus", status)

    def _halt(self, place: float) -> None:
        self.turn += 1
        self.place, self.since = place, None
        if self.sound is not None:
            self.sound.pause()

    def _go(self) -> None:
        self._status()
        end = self.end
        if not self.rate or not self.ready or self.since is not None or self.place >= end > 0 and self.rate > 0:
            return
        self.since, turn = self._now(), self.turn
        if self.rate > 0:
            later(self.R, (end - self.place) / self.rate, lambda: self._ended(turn))
        else:
            later(self.R, self.place / -self.rate, lambda: turn == self.turn and self.set_rate(0.0))
        self._play_sound()
        for token in self.observers:
            self._wait(token, turn)
        if self.screens:
            self._film(turn)

    def _play_sound(self) -> None:
        from .audio import Player, read_sound

        recording = _of(self.R, self.item)
        if self.sound is None and recording.first("soun") is not None and appkit.app_state(self.R).backend is not None:
            try:
                with open(recording.path, "rb") as f:
                    self.sound = Player(self.R, read_sound(f.read()), lambda: None)
            except (OSError, ValueError):
                return
        if self.sound is not None:
            self.level()
            if self.rate == 1.0 and self.place < self.sound.sound.seconds:
                self.sound.place = self.place
                self.sound.play()

    def level(self) -> None:
        if self.sound is not None:
            bag = _bag(self.R, self.player)
            self.sound.set_level(0.0 if bag.get("muted", (0,))[0] else bag.get("volume", (0, 1.0))[1])

    def seek(self, to: float) -> None:
        self._halt(max(0.0, min(to, self.end)) if self.ready else max(0.0, to))
        if self.item:
            post_notification(self.R, "AVPlayerItemTimeJumpedNotification", self.item)
        self._go()
        self._tell()
        self.show()

    def _ended(self, turn: int) -> None:
        if turn != self.turn:
            return
        R, item = self.R, self.item
        action = _bag(R, self.player).get("actionAtItemEnd", (0 if R.is_kind(self.player, "AVQueuePlayer") else 1,))[0]
        self._halt(self.end)
        if action == 1:                                    # AVPlayerActionAtItemEndPause
            self.set_rate(0.0)
        else:
            self._tell()
        self.show()
        post_notification(R, "AVPlayerItemDidPlayToEndTimeNotification", item)
        for looper in R.state.get(("loopers", self.player), []):
            if self.item == item:
                _change(R, looper, "loopCount", bag_value(R, looper, "loopCount") + 1)
                return self.seek(0.0)
        if action == 0 and self.item == item:              # ...Advance
            R.send(self.player, "advanceToNextItem")

    # -------------------------------------------------- who wants to know
    def _wait(self, token: int, turn: int) -> None:
        often, _block = self.observers[token]
        here, rate = self.time, self.rate
        if isinstance(often, list):
            ahead = [t for t in often if (t > here + 1e-6 if rate > 0 else t < here - 1e-6)]
            if not ahead:
                return
            to = min(ahead) if rate > 0 else max(ahead)
        else:
            to = ((math.floor(here / often + 1e-6) + 1) if rate > 0 else (math.ceil(here / often - 1e-6) - 1)) * often
        if 0 <= to <= self.end + 1e-6:
            later(self.R, max(0.001, (to - here) / rate), lambda: self._due(token, turn))

    def _due(self, token: int, turn: int) -> None:
        if turn == self.turn and token in self.observers:
            self._tell(token)
            if turn == self.turn and token in self.observers:
                self._wait(token, turn)

    def _tell(self, token: int = 0) -> None:
        """Tells one of the time; or all that ask for it regularly, when it starts, stops or jumps."""
        for t in [token] if token else [t for t, (often, _b) in self.observers.items() if not isinstance(often, list)]:
            if t in self.observers:
                often, block = self.observers[t]
                if isinstance(often, list):
                    call_block(self.R, block)
                else:
                    with_times(self.R, block, time_at(self.time))

    # -------------------------------------------------- pictures
    def picture(self):
        recording = _of(self.R, self.item) if self.ready else None
        if recording is None or recording.first("vide") is None:
            return None
        if self.pictures is None:
            self.pictures = Pictures(recording)
        backend = appkit.app_state(self.R).backend
        return self.pictures.at(self.time, 0.3 if getattr(backend, "real_time", True) else 10.0)

    def _film(self, turn: int) -> None:
        recording = _of(self.R, self.item)
        if turn != self.turn or recording is None or recording.first("vide") is None:
            return
        self.show()
        later(self.R, 1 / self.pictures.rate if self.pictures is not None else 0.1, lambda: self._film(turn))

    def show(self) -> None:
        """Has the layers and views that show it drawn again."""
        from .coreanimation import layer, touched

        R = self.R
        if not self.screens:
            return
        there = int(self.picture() is not None)
        for screen in self.screens:
            if bag_value(R, screen, "readyForDisplay") != there:
                _change(R, screen, "readyForDisplay", there)
            if R.is_kind(screen, "NSView"):
                R.send(screen, "setNeedsDisplay:", 1)
            else:
                touched(R, layer(R, screen))


def playback(R: Runtime, player: int) -> Optional[Playback]:
    if not player:
        return None
    if ("playback", player) not in R.state:
        R.state[("playback", player)] = Playback(R, player)
    return R.state[("playback", player)]


def _take(R: Runtime, obj: int, item: int) -> None:
    playback(R, obj).take(item)


@_new("AVPlayer", "setVolume:", "setMuted:")
def _player_level(R, obj, sel):
    _bag(R, obj)["volume" if sel == "setVolume:" else "muted"] = (0, R.f(0)) if sel == "setVolume:" else (R.x(2) & 0xFF, 0.0)
    playback(R, obj).level()


kept("AVPlayer", muted=0, allowsExternalPlayback=1, automaticallyWaitsToMinimizeStalling=1, preventsDisplaySleepDuringVideoPlayback=1,
     appliesMediaSelectionCriteriaAutomatically=1, audioOutputDeviceUniqueID="@", currentItem="@", audiovisualBackgroundPlaybackPolicy=1, error="@")
kept("AVPlayer", actionAtItemEnd=1)
kept("AVQueuePlayer", actionAtItemEnd=0)
kept_float("AVPlayer", volume=1.0, defaultRate=1.0)


@_new("AVPlayer", "status")
def _player_status(R, obj, sel):
    R.ret(1)


@_new("AVPlayer", "timeControlStatus")
def _time_control(R, obj, sel):
    R.ret(bag_value(R, obj, "timeControlStatus"))


@_new("AVPlayer", "reasonForWaitingToPlay")
def _reason(R, obj, sel):
    waits = bag_value(R, obj, "timeControlStatus") == 1
    R.ret(new_string(R, "AVPlayerWaitingWhileEvaluatingBufferingRateReason" if playback(R, obj).item else "AVPlayerWaitingWithNoItemToPlayReason") if waits else 0)


@_new("AVPlayer", "rate")
def _rate(R, obj, sel):
    R.ret_f(playback(R, obj).rate)


@_new("AVPlayer", "play", "pause", "setRate:", "playImmediatelyAtRate:")
def _player_rate(R, obj, sel):
    playback(R, obj).set_rate(0.0 if sel == "pause" else _bag(R, obj).get("defaultRate", (0, 1.0))[1] if sel == "play" else R.f(0))


@_new("AVPlayer", "cancelPendingPrerolls", "setRate:time:atHostTime:")
def _player_nothing(R, obj, sel):
    pass


@_new("AVPlayer", "seekToTime:", "seekToTime:toleranceBefore:toleranceAfter:", "seekToTime:completionHandler:",
      "seekToTime:toleranceBefore:toleranceAfter:completionHandler:")
@_new("AVPlayerItem", "seekToTime:", "seekToTime:toleranceBefore:toleranceAfter:", "seekToTime:completionHandler:",
      "seekToTime:toleranceBefore:toleranceAfter:completionHandler:")
def _seek(R, obj, sel):
    t, block = read_time(R, R.x(2)), R.x(5 if "tolerance" in sel else 3) if sel.endswith("Handler:") else 0
    block = R.send(block, "copy") if block else 0
    p = playback(R, R.state.get(("player", obj), 0) if R.is_kind(obj, "AVPlayerItem") else obj)
    good = p is not None and bool(p.item) and t.flags & VALID != 0 and not math.isnan(t.seconds)
    if good:
        p.seek(t.seconds)
    if block:
        later(R, 0.0, lambda: call_block(R, block, int(good)))


@_new("AVPlayer", "addPeriodicTimeObserverForInterval:queue:usingBlock:", "addBoundaryTimeObserverForTimes:queue:usingBlock:")
def _observer(R, obj, sel):
    from .foundation_collections import _items
    from .foundation_objects import value_bytes

    if "Boundary" in sel:
        often = sorted(Time(*struct.unpack("<qiIq", value_bytes(R, v)[:24].ljust(24, b"\0"))).seconds for v in _items(R, R.x(2)))
    else:
        t = read_time(R, R.x(2))
        often = max(1 / 60, t.seconds) if t.numeric else 1.0
    block, p, token = R.send(R.x(4), "copy"), playback(R, obj), R.send(R.host("NSObject").addr, "new")
    p.observers[token] = often, block
    if p.since is not None:
        p._wait(token, p.turn)
    R.ret(token)


@_new("AVPlayer", "removeTimeObserver:")
def _forget_observer(R, obj, sel):
    playback(R, obj).observers.pop(R.x(2), None)


@_new("AVPlayer", "replaceCurrentItemWithPlayerItem:")
def _replace(R, obj, sel):
    if R.x(2) != bag_value(R, obj, "currentItem"):
        _take(R, obj, R.x(2))


@_new("AVQueuePlayer", "items")
def _queue_items(R, obj, sel):
    R.ret(new_array(R, R.state.get(("queue", obj), [])))


@_new("AVQueuePlayer", "insertItem:afterItem:", "removeItem:", "removeAllItems", "advanceToNextItem", "canInsertItem:afterItem:")
def _queue_change(R, obj, sel):
    items = R.state.setdefault(("queue", obj), [])
    if sel.startswith("canInsert"):
        return R.ret(1)
    if sel.startswith("insert"):
        after = R.x(3)
        items.insert(items.index(after) + 1 if after in items else len(items), R.send(R.x(2), "retain"))
        if len(items) == 1:
            _take(R, obj, items[0])
    elif sel == "removeAllItems":
        items.clear()
        _take(R, obj, 0)
    elif sel == "removeItem:":
        if R.x(2) in items:
            items.remove(R.x(2))
    elif items:
        items.pop(0)
        _take(R, obj, items[0] if items else 0)


@_cls_new("AVPlayerLooper", "playerLooperWithPlayer:templateItem:", "playerLooperWithPlayer:templateItem:timeRange:")
def _looper(R, cls, sel):
    R.ret(R.send(R.send(cls, "alloc"), "initWithPlayer:templateItem:timeRange:", R.x(2), R.x(3)))


@_new("AVPlayerLooper", "initWithPlayer:templateItem:timeRange:", "initWithPlayer:templateItem:timeRange:existingItemsOrdering:")
def _looper_init(R, obj, sel):
    player, item = R.x(2), R.x(3)
    if player and item:
        copy = R.send(item, "copy")
        R.send(player, "removeAllItems")
        R.send(player, "insertItem:afterItem:", copy, 0)
        R.state.setdefault(("loopers", player), []).append(obj)
        _bag(R, obj).update(player=(player, 0.0), item=(copy, 0.0))
    R.ret(obj)


@_new("AVPlayerLooper", "disableLooping")
def _looper_off(R, obj, sel):
    loopers = R.state.get(("loopers", bag_value(R, obj, "player")), [])
    if obj in loopers:
        loopers.remove(obj)


@_new("AVPlayerLooper", "status", "loopCount", "error")
def _looper_status(R, obj, sel):
    R.ret(1 if sel == "status" else bag_value(R, obj, sel))


@_new("AVPlayerLooper", "loopingPlayerItems")
def _looper_items(R, obj, sel):
    R.ret(new_array(R, [bag_value(R, obj, "item")] if bag_value(R, obj, "item") else []))


def _shows(R: Runtime, screen: int, player: int) -> None:
    """A layer or a view gets its player."""
    from .coreanimation import layer

    before = bag_value(R, screen, "player")
    if before and screen in playback(R, before).screens:
        playback(R, before).screens.remove(screen)
    _bag(R, screen)["player"] = (R.send(player, "retain") if player else 0, 0.0)
    if R.is_kind(screen, "NSView"):
        appkit.view(R, screen).kind = "movie"
    else:
        layer(R, screen).picture = (lambda: playback(R, player).picture()) if player else None
    if player:
        p = playback(R, player)
        p.screens.append(screen)
        p.show()
        if p.since is not None:
            p._film(p.turn)


@_new("AVPlayerLayer", "setPlayer:")
@_new("AVPlayerView", "setPlayer:")
def _set_player(R, obj, sel):
    _shows(R, obj, R.x(2))


@_new("AVPlayerLayer", "setVideoGravity:")
def _layer_gravity(R, obj, sel):
    from .coreanimation import layer, put

    _bag(R, obj)["videoGravity"] = (R.send(R.x(2), "retain") if R.x(2) else 0, 0.0)
    put(R, layer(R, obj), "contentsGravity", _gravity(R, obj))


def _gravity(R: Runtime, screen: int) -> str:
    said = bag_value(R, screen, "videoGravity")
    return {"AVLayerVideoGravityResizeAspectFill": "resizeAspectFill", "AVLayerVideoGravityResize": "resize"}.get(
        py_str(R, said) if said else "", "resizeAspect")


kept("AVPlayerLayer", player="@", videoGravity="@", pixelBufferAttributes="@")
kept("AVPlayerView", player="@", videoGravity="@", controlsStyle=1, showsFullScreenToggleButton=0, showsSharingServiceButton=0, showsFrameSteppingButtons=0,
     allowsPictureInPicturePlayback=0, updatesNowPlayingInfoCenter=1, delegate="@", allowsVideoFrameAnalysis=0)


@_new("AVPlayerLayer", "init")
def _layer_init(R, obj, sel):
    from .coreanimation import layer

    layer(R, obj).props["contentsGravity"] = "resizeAspect"
    R.ret(obj)


@_cls_new("AVPlayerLayer", "playerLayerWithPlayer:")
def _player_layer(R, cls, sel):
    player = R.x(2)
    obj = R.send(R.send(cls, "alloc"), "init")
    R.send(obj, "setPlayer:", player)
    R.ret(obj)


@_new("AVPlayerLayer", "isReadyForDisplay", "readyForDisplay")
@_new("AVPlayerView", "isReadyForDisplay", "readyForDisplay")
def _ready_to_show(R, obj, sel):
    R.ret(bag_value(R, obj, "readyForDisplay"))


def _place(R: Runtime, screen: int, w: float, h: float) -> tuple:
    """Where the picture is in a layer or view of this size: x, y, width, height."""
    p = playback(R, bag_value(R, screen, "player"))
    recording = _of(R, p.item) if p is not None and p.ready else None
    iw, ih = recording.size if recording is not None else (0.0, 0.0)
    if not iw or not ih:
        return 0.0, 0.0, 0.0, 0.0
    gravity = _gravity(R, screen)
    if gravity == "resize":
        return 0.0, 0.0, w, h
    k = (min if gravity == "resizeAspect" else max)(w / iw, h / ih)
    return (w - iw * k) / 2, (h - ih * k) / 2, iw * k, ih * k


@_new("AVPlayerLayer", "videoRect")
@_new("AVPlayerView", "videoBounds")
def _where(R, obj, sel):
    if R.is_kind(obj, "NSView"):
        w, h = appkit.view(R, obj).frame[2:]
    else:
        from .coreanimation import layer

        w, h = layer(R, obj)["bounds"][2:]
    R.ret_d(*_place(R, obj, w, h))


def _draw_player(R: Runtime, v, painter) -> None:
    p = playback(R, bag_value(R, v.obj, "player"))
    w, h = v.frame[2:]
    painter.fill_rect((0.0, 0.0, w, h), (0.0, 0.0, 0.0, 1.0))
    picture = p.picture() if p is not None else None
    if picture is not None:
        painter.image(_place(R, v.obj, w, h), *picture, 1.0)


appkit.HOST_DRAW["movie"] = _draw_player


@_new("AVPlayerView", "mouseDown:")
def _click_player(R, obj, sel):
    p = playback(R, bag_value(R, obj, "player"))
    if p is not None and p.item and _bag(R, obj).get("controlsStyle", (1,))[0]:                                # (0: without any controls)
        if not p.rate and p.time >= p.end:
            p.seek(0.0)
        p.set_rate(0.0 if p.rate else 1.0)


# ======================================================================= cameras: there are none

@_cls_new("AVCaptureDevice", "devices", "devicesWithMediaType:")
def _devices(R, cls, sel):
    R.ret(new_array(R, []))


@_cls_new("AVCaptureDevice", "defaultDeviceWithMediaType:", "defaultDeviceWithDeviceType:mediaType:position:", "deviceWithUniqueID:")
def _no_device(R, cls, sel):
    R.ret(0)


@_cls_new("AVCaptureDevice", "authorizationStatusForMediaType:")
def _camera_status(R, cls, sel):
    R.ret(2)                                              # denied


@_cls_new("AVCaptureDevice", "requestAccessForMediaType:completionHandler:")
def _camera_ask(R, cls, sel):
    block = R.send(R.x(3), "copy")
    later(R, 0.0, lambda: call_block(R, block, 0))


@_cls_new("AVCaptureDeviceDiscoverySession", "discoverySessionWithDeviceTypes:mediaType:position:")
def _discovery(R, cls, sel):
    R.ret(R.send(R.send(cls, "alloc"), "init"))


@_new("AVCaptureDeviceDiscoverySession", "devices")
def _discovered(R, obj, sel):
    R.ret(new_array(R, []))


@_new("AVCaptureSession", "canAddInput:", "canAddOutput:", "canSetSessionPreset:", "isRunning", "isInterrupted")
def _session_no(R, obj, sel):
    R.ret(0)


@_new("AVCaptureSession", "addInput:", "addOutput:", "removeInput:", "removeOutput:", "beginConfiguration", "commitConfiguration", "startRunning",
      "stopRunning")
def _session_nothing(R, obj, sel):
    pass


@_new("AVCaptureSession", "inputs", "outputs", "connections")
def _session_lists(R, obj, sel):
    R.ret(new_array(R, []))


kept("AVCaptureSession", sessionPreset="@")
