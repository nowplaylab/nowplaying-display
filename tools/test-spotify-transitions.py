"""Проверка смены трека без управления настоящим проигрывателем."""
import asyncio
import datetime as dt
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pc'))
import server as s
import spotify_window


def session(title, seconds=100, age=0, app='Spotify.exe', thumbnail=None):
    props = Obj(title=title, artist='A', album_title='album', thumbnail=thumbnail)
    tl = Obj(start_time=dt.timedelta(), end_time=dt.timedelta(seconds=seconds),
             position=dt.timedelta(seconds=4), last_updated_time=dt.datetime.now()-dt.timedelta(seconds=age))
    return Obj(source_app_user_model_id=app, try_get_media_properties_async=AsyncMock(return_value=props),
               get_timeline_properties=lambda:tl, get_playback_info=lambda:Obj(playback_status=s.Status.PLAYING))


class TestTransitions(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.rows = []
        self.mgr = Obj(get_sessions=lambda:self.rows,
                       get_current_session=lambda:self.rows[0] if self.rows else None)
        for obj, attr, mock in [
            (s,'current',{}), (s,'state',s.state.copy()), (s,'itunes_jobs',{}),
            (s,'improve_art',AsyncMock()), (s,'want_lyrics',Mock(return_value=False)),
            (s.CLIPS,'request',Mock()), (s.VLC,'now',AsyncMock(return_value=None)),
            (spotify_window,'window_track',Mock(return_value=None))]:
            self.enterContext(patch.object(obj,attr,mock))

    async def poll(self):
        await s.update_state({'http':None},self.mgr)
        return s.state['title']

    async def test_short(self):
        self.rows=[session('intro',20)]
        self.assertEqual(await self.poll(),'intro')
        self.rows[0].try_get_media_properties_async.assert_awaited_once()
        self.rows=[session('short',20,app='browser')]
        self.assertIsNone(await s.pick_session(self.mgr))

    async def test_duplicate_session(self):
        self.rows=[session('old',age=10),session('new')]
        self.assertEqual(await self.poll(),'new')

    async def test_missing(self):
        self.rows=[session('one')]
        await self.poll()
        self.rows=[]
        self.assertEqual(await self.poll(),'one')
        s.state['measured_at']-=2000
        self.assertEqual(await self.poll(),'')

    async def test_window(self):
        self.rows=[session('one')]
        spotify_window.window_track.return_value=('one','A')
        await self.poll()
        spotify_window.window_track.return_value=('two','A')
        self.assertEqual(await self.poll(),'one')
        self.assertEqual(await self.poll(),'two')
        self.assertEqual(s.state['duration_ms'],0)
        tid=s.state['track_id']
        self.rows=[session('two')]
        self.assertEqual(await self.poll(),'two')
        self.assertEqual(s.state['track_id'],tid)
        self.assertEqual(s.state['duration_ms'],100000)
        self.rows=[session('three')]
        for _ in range(3):
            self.assertEqual(await self.poll(),'three')

    async def test_late_cover(self):
        gate=asyncio.Event()
        async def late(ref):
            await gate.wait()
            return b'old'
        with patch.object(s,'read_thumbnail',late), patch.object(s,'set_art') as save:
            self.rows=[session('one',thumbnail=True)]
            self.assertEqual(await asyncio.wait_for(self.poll(),.3),'one')
            self.rows=[session('two')]
            self.assertEqual(await self.poll(),'two')
            gate.set()
            await asyncio.gather(*s.thumbnail_jobs.values())
            save.assert_not_called()


class TestRefresh(unittest.IsolatedAsyncioTestCase):
    async def test_refresh(self):
        old = dict(synced=[dict(t=0)], plain='test', source='spicy', attribution=None)
        meta = dict(at=s.time.time()-1801, tries=1, complete=True, dur=100000, revision=10)
        with patch.object(s,'lyrics',{'song':old}), patch.object(s,'lyrics_meta',{'song':meta}), \
                patch.object(s,'state',{'playing':True}), patch.object(s,'lyrics_dir',return_value='.'), \
                patch.object(s.synced_lyrics,'fetch',AsyncMock(return_value=s.synced_lyrics.Lyrics())):
            self.assertTrue(s.want_lyrics('song',100000))
            await s.fetch_lyrics({'http':None},'song','test','mock','',100000)
            self.assertIs(s.lyrics['song'],old)
            self.assertEqual(s.lyrics_meta['song']['revision'],10)
            self.assertFalse(s.want_lyrics('song',100000))
            self.assertFalse(s.want_lyrics('song',120000))
            self.assertTrue(s.want_lyrics('song',120000))

    def test_expired_miss(self):
        meta = dict(at=s.time.time()-601, tries=4, complete=False, dur=100000)
        with patch.object(s,'lyrics_meta',{'song':meta}), patch.object(s,'state',{'playing':False}):
            self.assertFalse(s.want_lyrics('song',100000))
            s.state['playing']=True
            self.assertTrue(s.want_lyrics('song',100000))


if __name__ == '__main__':
    unittest.main()
