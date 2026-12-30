"""Unit tests of domain/API dispatch only. No HTTP, SMS or native app tests."""
import datetime as dt
import json
from pathlib import Path
import tempfile
import threading
import unittest
import server as s

class DomainTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old_db=s.DB_PATH
        self.old_now=s.now
        s.DB_PATH=str(Path(self.temp.name)/'test.sqlite3')
        s.now=lambda: dt.datetime(2026,12,29,14,42,tzinfo=s.IST)
        s.initialize()
        self.db=s.connect()
        self.customer=self.user('customer')
        self.owner=self.user('owner')
        self.admin=self.user('admin')
        self.data={'machine_id':'demo-machine-1','date':'2026-12-30','hour':9,
            'hours':2,'acres':1,'mode':'pickup','address':'', 'request_key':'test-request'}

    def tearDown(self):
        self.db.close()
        s.DB_PATH=self.old_db
        s.now=self.old_now
        self.temp.cleanup()

    def user(self,role):
        return dict(self.db.execute('SELECT * FROM users WHERE id=?',('demo-'+role,)).fetchone())

    def payload(self,changes=None):
        d={**self.data,**(changes or {})}
        d['expected_total_paise']=s.make_quote(self.db,self.customer,d)['quote']['total_paise']
        return d

    def create(self):
        return s.book(self.db,self.customer,self.payload())

    def profile(self,**changes):
        p=json.loads(self.customer['profile'])
        p.update(changes)
        return {**p,'name':'Test farmer','mobile':'9000000000'}

    def test_seed_and_catalog(self):
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM users').fetchone()[0],3)
        self.assertEqual(len(s.list_machines(self.db,self.customer,{})),31)

    def test_login_and_auth(self):
        result=s.login(self.db,{'pin':'test-secret','role':'customer'},'test-secret')
        self.assertEqual(s.authenticate(self.db,result['token'])['role'],'customer')
        stored=self.db.execute('SELECT token_hash FROM sessions').fetchone()[0]
        self.assertNotEqual(stored,result['token'])

    def test_bad_pin(self):
        with self.assertRaises(s.ApiError):
            s.login(self.db,{'pin':'wrong','role':'admin'},'test-secret')

    def test_disabled_login(self):
        with self.assertRaises(s.ApiError):
            s.login(self.db,{'pin':'x','role':'admin'},'')

    def test_multiple_demo_accounts(self):
        data={'pin':'test-secret','role':'customer','mobile':'9000000001'}
        a=s.login(self.db,data,'test-secret')
        b=s.login(self.db,data,'test-secret')
        self.assertEqual(a['user']['id'],b['user']['id'])
        self.assertEqual(s.dashboard(self.db,self.admin)['registered'],4)

    def test_session_expiry(self):
        a=s.login(self.db,{'pin':'x','role':'customer'},'x')
        s.now=lambda: dt.datetime(2026,12,30,14,42,tzinfo=s.IST)
        with self.assertRaises(s.ApiError): s.authenticate(self.db,a['token'])

    def test_logout_revokes(self):
        a=s.login(self.db,{'pin':'x','role':'customer'},'x')
        s.route(self.db,'POST','/logout',{},a['token'])
        with self.assertRaises(s.ApiError): s.authenticate(self.db,a['token'])

    def test_profile_and_optional_data(self):
        r=s.save_profile(self.db,self.customer,self.profile(aadhaar4='1234',income='250000'))
        self.assertEqual(r['profile']['aadhaar4'],'1234')

    def test_full_aadhaar_rejected(self):
        with self.assertRaises(s.ApiError):
            s.save_profile(self.db,self.customer,self.profile(aadhaar4='123456789012'))

    def test_consent_required(self):
        with self.assertRaises(s.ApiError):
            s.save_profile(self.db,self.customer,self.profile(consent=False))

    def test_district_must_match_state(self):
        with self.assertRaises(s.ApiError):
            s.save_profile(self.db,self.customer,self.profile(state='Kerala',district='Bengaluru Urban'))

    def test_owner_cannot_write_customer_profile(self):
        with self.assertRaises(s.ApiError): s.save_profile(self.db,self.owner,self.profile())

    def test_base_pricing_small(self):
        q=s.make_quote(self.db,self.customer,self.data)['quote']
        self.assertEqual(q['base_paise'],144000)
        self.assertEqual(q['total_paise'],144000)
        self.assertEqual(q['tier'],'small')

    def test_discount_not_stacked_and_delivery_full(self):
        s.save_profile(self.db,self.customer,self.profile(category='SC',gender='Woman',fpo=True))
        self.customer=self.user('customer')
        q=s.make_quote(self.db,self.customer,{**self.data,'mode':'delivery','address':'Test farm'})['quote']
        self.assertEqual(q['discount_percent'],50)
        self.assertEqual(q['total_paise'],102000)

    def test_fpo_discount(self):
        s.save_profile(self.db,self.customer,self.profile(fpo=True))
        q=s.make_quote(self.db,self.user('customer'),self.data)['quote']
        self.assertEqual(q['discount_percent'],10)
        self.assertEqual(q['total_paise'],129600)

    def test_medium_large_tiers(self):
        for acres,tier,total in [(7,'medium',160000),(12,'large',176000)]:
            s.save_profile(self.db,self.customer,self.profile(land_acres=acres))
            q=s.make_quote(self.db,self.user('customer'),self.data)['quote']
            self.assertEqual((q['tier'],q['total_paise']),(tier,total))

    def test_date_outside_window(self):
        for day in ['2026-12-28','2027-01-12']:
            with self.assertRaises(s.ApiError): s.window({**self.data,'date':day})

    def test_past_today(self):
        with self.assertRaises(s.ApiError): s.window({**self.data,'date':'2026-12-29','hour':9})

    def test_window_end_boundary(self):
        with self.assertRaises(s.ApiError):
            s.window({**self.data,'date':'2027-01-11','hour':23,'hours':2})

    def test_bad_hours(self):
        for hours in [0,0.7,13,float('nan')]:
            with self.assertRaises(s.ApiError): s.window({**self.data,'hours':hours})

    def test_booking_and_idempotency(self):
        p=self.payload()
        a=s.book(self.db,self.customer,p)
        b=s.book(self.db,self.customer,p)
        self.assertEqual(a['id'],b['id'])
        self.assertEqual(len(s.bookings(self.db,self.customer)),1)

    def test_overlap_rejected(self):
        p=self.payload({'request_key':'second'})
        self.create()
        with self.assertRaises(s.ApiError): s.book(self.db,self.customer,p)

    def test_adjacent_slots_allowed(self):
        self.create()
        b=s.book(self.db,self.customer,self.payload({'hour':11,'request_key':'adjacent'}))
        self.assertTrue(b['id'].startswith('YS-'))

    def test_cancel_releases_slot(self):
        b=self.create()
        s.change_booking(self.db,self.customer,b['id'],{'action':'cancel'})
        self.assertTrue(s.make_quote(self.db,self.customer,self.data))

    def test_price_change_must_requote(self):
        p=self.payload()
        self.db.execute('UPDATE machines SET rate_paise=90000 WHERE id=?',(self.data['machine_id'],))
        with self.assertRaises(s.ApiError): s.book(self.db,self.customer,p)

    def test_customer_cannot_accept_or_complete(self):
        b=self.create()
        for action in ['accept','complete','start']:
            with self.assertRaises(s.ApiError): s.change_booking(self.db,self.customer,b['id'],{'action':action})

    def test_owner_return_workflow_and_single_rating(self):
        b=self.create()
        for user,action in [(self.owner,'accept'),(self.owner,'start'),(self.customer,'return'),(self.owner,'complete')]:
            s.change_booking(self.db,user,b['id'],{'action':action})
        s.change_booking(self.db,self.customer,b['id'],{'action':'rate','rating':5})
        self.assertEqual(s.bookings(self.db,self.customer)[0]['rating'],5)
        with self.assertRaises(s.ApiError): s.change_booking(self.db,self.customer,b['id'],{'action':'rate','rating':4})

    def test_in_use_conservatively_blocks_later_slots(self):
        b=self.create()
        for action in ['accept','start']: s.change_booking(self.db,self.owner,b['id'],{'action':action})
        with self.assertRaises(s.ApiError): s.make_quote(self.db,self.customer,{**self.data,'date':'2027-01-02'})

    def test_private_bookings(self):
        self.create()
        self.db.execute("INSERT INTO users(id,role,name) VALUES('other','customer','Other')")
        other=dict(self.db.execute("SELECT * FROM users WHERE id='other'").fetchone())
        self.assertEqual(s.bookings(self.db,other),[])
        with self.assertRaises(s.ApiError):
            s.change_booking(self.db,other,s.bookings(self.db,self.customer)[0]['id'],{'action':'cancel'})

    def test_admin_stats_and_masking(self):
        self.create()
        d=s.dashboard(self.db,self.admin)
        self.assertEqual((d['bookings'],d['registered'],d['payments_collected_paise']),(1,3,0))
        self.assertTrue(d['users'][0]['mobile'].startswith('******'))
        with self.assertRaises(s.ApiError): s.dashboard(self.db,self.customer)

    def test_machine_approval(self):
        data={'type':'tractor','title':'Test tractor','centre':'Test centre','lat':13,'lng':77,
              'hourly_inr':850,'delivery_inr':200,'details':'Fuel terms agreed','active':True}
        r=s.save_machine(self.db,self.owner,data)
        self.assertEqual(self.db.execute('SELECT approved FROM machines WHERE id=?',(r['id'],)).fetchone()[0],0)
        s.save_machine(self.db,self.admin,{'approved':True},r['id'])
        s.save_machine(self.db,self.owner,data,r['id'])
        self.assertEqual(self.db.execute('SELECT approved FROM machines WHERE id=?',(r['id'],)).fetchone()[0],0)

    def test_policy_validation_and_authorization(self):
        with self.assertRaises(s.ApiError): s.save_policy(self.db,self.customer,s.DEFAULT_POLICY)
        with self.assertRaises(s.ApiError):
            s.save_policy(self.db,self.admin,{**s.DEFAULT_POLICY,'priority_discount':2})
        self.assertTrue(s.save_policy(self.db,self.admin,s.DEFAULT_POLICY)['ok'])

    def test_delete_blocked_by_active_booking(self):
        self.create()
        with self.assertRaises(s.ApiError): s.delete_account(self.db,self.customer)

    def test_delete_account_revokes_sessions(self):
        a=s.login(self.db,{'pin':'x','role':'customer'},'x')
        s.delete_account(self.db,self.customer)
        with self.assertRaises(s.ApiError): s.authenticate(self.db,a['token'])
        self.assertEqual(self.db.execute("SELECT profile FROM users WHERE id='demo-customer'").fetchone()[0],'{}')

    def test_distance_and_filter(self):
        self.assertEqual(s.distance(13,77,13,77),0)
        rows=s.list_machines(self.db,self.customer,{'type':'tractor'})
        self.assertEqual(len(rows),1)
        self.assertEqual(s.list_machines(self.db,self.customer,{'lat':0,'lng':0,'radius':1}),[])

    def test_sqlite_writer_lock(self):
        other=s.connect()
        other.execute('PRAGMA busy_timeout=0')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            with self.assertRaises(s.sqlite3.OperationalError):
                other.execute('BEGIN IMMEDIATE')
        finally:
            self.db.rollback()
            other.close()

    def test_cannot_start_while_previous_machine_is_out(self):
        first=self.create()
        second=s.book(self.db,self.customer,self.payload({'hour':11,'request_key':'later'}))
        for b in [first,second]:
            s.change_booking(self.db,self.owner,b['id'],{'action':'accept'})
        s.change_booking(self.db,self.owner,first['id'],{'action':'start'})
        with self.assertRaises(s.ApiError):
            s.change_booking(self.db,self.owner,second['id'],{'action':'start'})

    def test_concurrent_booking_one_winner(self):
        payload=self.payload()
        barrier=threading.Barrier(2)
        results=[]
        def worker(index):
            db=s.connect()
            try:
                barrier.wait(timeout=5)
                s.book(db,self.customer,{**payload,'request_key':f'race-{index}'})
                results.append('ok')
            except s.ApiError:
                results.append('conflict')
            finally:
                db.close()
        ts=[threading.Thread(target=worker,args=(i,)) for i in range(2)]
        started=[]
        try:
            for thread in ts:
                thread.start()
                started.append(thread)
        except RuntimeError as exc:
            barrier.abort()
            for thread in started: thread.join(timeout=6)
            if "can't start new thread" in str(exc):
                self.skipTest("Workspace cannot start new threads; concurrency not verified")
            raise
        for thread in ts: thread.join(timeout=10)
        self.assertEqual(sorted(results),['conflict','ok'])

if __name__=='__main__':
    unittest.main(verbosity=2)
