import ct_pb2
import kaltura
import json

# Example playlist
# https://mediaspace.illinois.edu/playlist/details/0_oghdca8c/categoryid/178284601


def testKaltura():
    k = kaltura.KalturaProvider()

    request = ct_pb2.PlaylistRequest()

    request.Url = 42
    servername, isPlaylist, id = k.extractKalturalChannelPlaylistResource(
        request)
    assert(servername == 'mediaspace.illinois.edu')
    assert(isinstance(isPlaylist, bool) and not isPlaylist)
    assert(isinstance(id, int) and id == 42)

    request.Url = 'https://mediaspace.illinois.edu/playlist/1_rfz3i45g'
    servername, isPlaylist, id = k.extractKalturalChannelPlaylistResource(
        request)
    assert(servername == 'mediaspace.illinois.edu')
    assert(isinstance(isPlaylist, bool) and isPlaylist)
    assert(id == '1_rfz3i45g')

    request.Url = 'https://mediaspace.illinois.edu/channel/123'
    servername, isPlaylist, id = k.extractKalturalChannelPlaylistResource(
        request)
    assert(servername == 'mediaspace.illinois.edu')
    assert(isinstance(isPlaylist, bool) and not isPlaylist)
    assert(isinstance(id, int) and id == 123)


# ---- Offline tests: a fake Kaltura client, so no credentials or network needed ----

class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _FakeKalturaClient:
    # categories: {id: fullIds}, entries: {categoryId: [entryIds]}, media: {entryId: createdAt}
    def __init__(self, categories, entries, media):
        outer = self

        class Category:
            def get(self, id):
                return _Obj(id=id, fullIds=categories[id], fullName='cat' + str(id))

            def list(self, f, pager):
                matches = [_Obj(id=id) for id, full in sorted(categories.items())
                           if full.startswith(f.fullIdsStartsWith)]
                start = (pager.pageIndex - 1) * pager.pageSize
                return _Obj(objects=matches[start:start + pager.pageSize])

        class CategoryEntry:
            def list(self, f, pager):
                outer.categoryIdIn = f.categoryIdIn
                ids = [int(x) for x in f.categoryIdIn.split(',')]
                found = [_Obj(entryId=e) for c in ids for e in entries.get(c, [])]
                start = (pager.pageIndex - 1) * pager.pageSize
                return _Obj(objects=found[start:start + pager.pageSize])

        class Media:
            def get(self, id, version):
                if id not in media:
                    raise Exception('ENTRY_ID_NOT_FOUND ' + id)
                return _Obj(id=id, downloadUrl='https://example/' + id, name=id, description='',
                            createdAt=media[id], referenceId='', duration=10, parentEntryId='')

        self.category = Category()
        self.categoryEntry = CategoryEntry()
        self.media = Media()


def _offlineProvider(client):
    # Skip __init__, which would open a real Kaltura session
    k = kaltura.KalturaProvider.__new__(kaltura.KalturaProvider)
    k.client = client
    return k


def testChannelIncludesDescendantCategories():
    # 100 is the course channel (no entries of its own, like Canvas/KAF), 101 its 'InContext' child,
    # 102 a grandchild, and 1000 is a sibling whose fullIds shares the prefix '1>100' but is not a descendant
    categories = {100: '1>100', 101: '1>100>101', 102: '1>100>101>102', 1000: '1>1000'}
    entries = {101: ['0_b', '0_a'], 102: ['0_c', '0_a'], 1000: ['0_x']}
    media = {'0_a': 300, '0_b': 100, '0_c': 200, '0_x': 50}
    client = _FakeKalturaClient(categories, entries, media)
    k = _offlineProvider(client)

    assert k.getKalturaCategoryAndDescendantIds(100) == [100, 101, 102]

    result = k.getMediaInfosForKalturaChannel({}, 100)
    # Deduplicated (0_a is in two categories), sibling excluded, sorted by createdAt
    assert [m['id'] for m in result] == ['0_b', '0_c', '0_a']
    assert client.categoryIdIn == '100,101,102'


def testChannelWithManyDescendantCategoriesIsPaged():
    categories = {100: '1>100'}
    categories.update({200 + i: '1>100>' + str(200 + i) for i in range(150)})
    k = _offlineProvider(_FakeKalturaClient(categories, {}, {}))
    ids = k.getKalturaCategoryAndDescendantIds(100)
    assert ids[0] == 100 and len(ids) == 151


def testBadEntryIsSkippedNotFatal():
    k = _offlineProvider(_FakeKalturaClient({}, {}, {'0_a': 1, '0_b': 2}))
    # Playlist content may contain whitespace; '0_missing' raises in media.get
    result = k.getSensibleMediaInfos(['0_a', ' 0_missing', ' 0_b '])
    assert [m['id'] for m in result] == ['0_a', '0_b']


def nolongervalidtestPlaylists():
    k = kaltura.KalturaProvider()

    playlisturl = 'https://mediaspace.illinois.edu/playlist/details/1_rfz3i45g'

    # See ct.proto
    request = ct_pb2.PlaylistRequest()
    request.Url = '42'  # should be ignored in preference for the playlist information
    request.metadata.json = '{"source":"' + playlisturl + '"}'

    result = json.loads(k.getPlaylistItems(request))
    assert len(result) == 3


def testChannels():
    k = kaltura.KalturaProvider()

    channelurl = 'https://mediaspace.illinois.edu/channel/266843702'
    request = ct_pb2.PlaylistRequest()
    request.Url = channelurl  # should be ignored
    request.metadata.json = '{"source":"' + channelurl + '"}'

    result = json.loads(k.getPlaylistItems(request))
    assert len(result) == 2   



def testChannels():
    k = kaltura.KalturaProvider()

    channelurl = 'https://mediaspace.illinois.edu/channel/Test%2BVideosB%2B2020_03_09/180228801'

    # See ct.proto
    request = ct_pb2.PlaylistRequest()
    request.Url = channelurl  # should be ignored
    request.metadata.json = '{"source":"' + channelurl + '"}'

    result = json.loads(k.getPlaylistItems(request))
    assert len(result) == 2

    # Old style Channel
    request = ct_pb2.PlaylistRequest()
    request.Url = '180228801'
    request.metadata.json = ''

    result = json.loads(k.getPlaylistItems(request))
    assert len(result) == 2

#       # https://mediaspace.illinois.edu/channel/CMN+210+%28O%27Gorman%29+Fall+2020/172117521

    # /channel/channelid/178650472

#     def extractKalturaPlaylistIdentifer(request=None, teststring=None):
#         # Sanity check does the source URL start with playlist?
#         # If not return None
#         try:
#             meta = json.loads(request.metadata.json if request else teststring )
#             # look for https:/.../playlist/

#             urlpath = urlparse(meta['source'] ).path

#             if not urlpath.startswith('/playlist/'):
#                 return None
#         except Exception:
#             return None # Missing key, json is null etc

#         # Next extract the playlist Id; it could be in different places (see examples at the top of this file)
#         try:
#             # Incase someone shortens
#             # https://mediaspace.illinois.edu/playlist/dedicated/178284601/1_ttfygvag/....
#             # to
#             #https://mediaspace.illinois.edu/playlist/dedicated/178284601/1_ttfygvag/
#             urlpath = urlpath.rstrip('/') # Unnecessary / at the end will not work with the logic below

#             path = urlpath.split('/')[1:] # skip the empty '' at the start
#             assert path[0] == 'playlist'
#             # e.g. [ 'playlist', 'dedicated', '178284601', '1_ttfygvag', '1_kk4q6ncg']
#             parts = len(path)
#             if parts <= 1: raise Exception() # No id

# #             e.g. https://mediaspace.illinois.edu/playlist/1_ttfygvag
#             if parts == 2 :
#                 return path[-1]

#             # https://mediaspace.illinois.edu/playlist/dedicated/178284601/1_ttfygvag/1_kk4q6ncg
#             if(parts>=4 and path[1] in ['dedicated']) : # Skip over the channel id (and we don't want the video id at the end)
#                 return path[3]

#             # For len 3 or 4, take the last item
#             # e.g.  https://mediaspace.illinois.edu/playlist/details/1_ttfygvag
#             if(parts <= 4):
#                 return path[-1]

#             return path[2]
#         except:
#             pass # We will generate an exception below

#         raise InvalidPlaylistInfoException("Invalid playlist,"+ urlpath)


#     # manual test
#     def testExtractKalturaPlaylist(self):
#         examples = ['https://mediaspace.illinois.edu/playlist/1_ttfygvag',
#         'https://mediaspace.illinois.edu/playlist/dedicated/178284601/1_ttfygvag/1_kk4q6ncg']
#         for url  in examples:
#             jsonstring = '{"source":"' + url + '"}'
#             assert( self.extractKalturaPlaylistIdentifer(teststring=jsonstring) == '1_ttfygvag')
