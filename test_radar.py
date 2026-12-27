import unittest
from datetime import datetime, timedelta, timezone
import radar

NOW = datetime(2026, 6, 10, tzinfo=timezone.utc)

def fixture(hours=48, views=6000, lang="en-US", duration="PT4M45S"):
    return dict(id="video", snippet=dict(title="How Some Skinny Guys Are Stronger Than Big Guys",
                channelId="ch",channelTitle="Example",defaultAudioLanguage=lang,
                publishedAt=(NOW-timedelta(hours=hours)).isoformat()),
                statistics=dict(viewCount=str(views)),contentDetails=dict(duration=duration))

def result(subs=2000,hidden=False,**kw):
    return radar.evaluate(fixture(**kw),dict(statistics=dict(subscriberCount=subs,
                          hiddenSubscriberCount=hidden)),NOW,50000)

class Tests(unittest.TestCase):
    def test_examples(self):
        for title in ["How Training Tendons Makes You Stronger Than Big Guys",
                      "Quit the Gym, Do Calisthenics (especially if you're skinny)",
                      "How to Do Isometric Holds (Full Guide)",
                      "How to Build a Bigger Chest With Just Push-Ups",
                      "How To Fix Skinny Arms FAST (Gym & Home)",
                      "Building muscle after 50 push-ups", "Hypertrophy Explained"]:
            self.assertIn(radar.classify(title)[0], radar.TOPICS,title)
        self.assertEqual(radar.classify("What Coffee on an Empty Stomach Actually Does to Your Body")[0],
                         "Hábitos e desempenho")

    def test_irrelevant(self):
        for title in ["Tendon rupture surgery","Calisthenics after 60","Weight loss for seniors",
                      "Pushups for belly fat","Coffee review","Muscle cars","Gym music","Strength training 50+"]:
            self.assertIsNone(radar.classify(title), title)

    def test_small_channels(self):
        self.assertIsNone(result(subs=50001,views=1000000))
        self.assertIsNone(result(hidden=True))
        self.assertIsNone(result(subs=20000,views=12000))
        self.assertIsNone(result(subs=1,views=300))
        self.assertIsNone(result(subs=0)["ratio"])

    def test_tiers(self):
        self.assertEqual(result(hours=71.999,views=3000)["tier"],"Emergente")
        self.assertIsNone(result(hours=73))
        self.assertEqual(result(hours=168,views=16800)["tier"],"Validado")
        self.assertIsNone(result(hours=168.001,views=20000))
        self.assertIsNone(result(duration="PT3M59S"))
        self.assertIsNone(result(lang="es-MX"))
        self.assertIsNone(result(hours=-1))

    def test_fresh(self):
        self.assertIsNone(result(hours=72))
        self.assertFalse(result(hours=72, views=10000)["fresh"])
        self.assertTrue(result(hours=71.999, views=10000)["fresh"])
        self.assertEqual(result(hours=9, subs=1000, views=1100)["tier"],"Sinal inicial")
        self.assertIsNone(result(hours=9, subs=1000, views=999))
        self.assertIsNone(result(hours=9, subs=5000, views=1100))
        self.assertIsNone(result(hours=13, subs=1000, views=1100))
        self.assertIsNone(result(hours=336, views=1000000))

    def test_ranking(self):
        self.assertGreater(result(subs=1000)["score"],result(subs=4000)["score"])
        self.assertGreater(result(hours=10)["score"],result(hours=48)["score"])
        self.assertGreater(result(duration="PT10M")["score"],result()["score"])

    def test_pipeline(self):
        calls=[]
        def api(route, **opts):
            calls.append(route)
            if route=="search":
                self.assertEqual((opts["regionCode"],opts["relevanceLanguage"]),("US","en"))
                days = 7 if opts["order"]=="viewCount" else 3
                self.assertEqual(opts["publishedAfter"],(NOW-timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ"))
                return [{"id":{"videoId":"video"}}]
            if route=="videos":
                self.assertEqual(opts["id"],"video")
                return [fixture()]
            return [dict(id="ch",statistics={"subscriberCount":"500"})]
        rows=radar.collect(NOW,50000,api,["push ups"])
        self.assertEqual(calls,["search"]*4+["videos","channels"])
        self.assertEqual(len(rows),1)
        rows[0]["title"]="<script>alert(1)</script>"
        self.assertIn("&lt;script&gt;",radar.render(rows,NOW,50000,False))

    def test_missing_duration_does_not_abort_collection(self):
        items = []
        for i, details in enumerate([{}, None, {"duration":None}, {"duration":"invalid"}]):
            video = fixture()
            video.update(id=str(i), contentDetails=details)
            items.append(video)
        del items[1]["contentDetails"]
        items.append(fixture())
        def request(route, **params):
            if route == "search":
                self.assertEqual(params["videoDuration"], "medium")
                return [{"id":{"videoId":v["id"]}} for v in items]
            if route == "videos":
                return items
            return [{"id":"ch","statistics":{"subscriberCount":"500"}}]
        rows = radar.collect(NOW,50000,request,["strength"],durations=("medium",))
        self.assertEqual([r["id"] for r in rows], ["video"])

    def test_partial(self):
        notices=[]
        def request(route, **params):
            if route=="search":
                if params["order"]=="viewCount":
                    raise radar.SearchLimit("quotaExceeded")
                return [{"id":{"videoId":"video"}}]
            if route=="videos":
                return [fixture()]
            return [{"id":"ch","statistics":{"subscriberCount":"500"}}]
        rows=radar.collect(NOW,50000,request,["strength"],notices=notices)
        self.assertEqual(len(rows),1)
        self.assertIn("Coleta parcial",radar.render(rows,NOW,50000,False,notices))

    def test_batch(self):
        sizes=[]
        def api(route,**opts):
            sizes.append(len(opts["id"].split(",")))
            return []
        list(radar.batches(api,"videos",map(str,range(107)),"statistics"))
        self.assertEqual(sizes,[50,50,7])
