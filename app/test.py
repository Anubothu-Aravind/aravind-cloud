import tempfile,os,sys,shutil
with tempfile.TemporaryDirectory() as tmp:
    shutil.copy('index.html',tmp)
    os.chdir(tmp)
    import app as a
    a.state["prefs94"]={"smart":False,"night":False}
    messages=[]
    real_send,real_notify=a.send,a.notify
    a.send=messages.append
    a.notify=lambda key,msg: messages.append(msg)
    t=a.dt.datetime(2026,12,26,7)
    a.tick(t)
    a.tick(t)
    assert len(messages)==1
    a.state['done']['0_2026-12-26']=True
    a.tick(t.replace(hour=13))
    a.tick(t.replace(hour=20))
    assert len(messages)==1
    a.tick(t+a.dt.timedelta(days=1))
    assert len(messages)==2
    assert len(a.agenda(t.date()))==2
    assert len(a.agenda(a.dt.date(2027,1,2)))==3
    assert 'CodeChef' in a.page(t.date(),'')
    print('Planner tests passed')
    # Test daily previews in a sandbox with mocked Telegram.
    a.state['events']['abc']=['Pay fees','2026-12-27','',0]
    a.state['events']['due']=['Book tickets','2026-12-24','',0]
    a.state['todos']={'abc':{},'due':{}}
    messages.clear()
    a.send_preview(t.replace(hour=19,minute=59))
    assert not messages
    a.send_preview(t.replace(hour=20))
    assert len(messages)==1
    assert all(x in messages[0] for x in ('LeetCode Weekly','07:30','08:00 start','Pay fees','Book tickets','Overdue'))
    a.state=a.json.loads(a.file.read_text())
    a.send_preview(t.replace(hour=21))
    assert len(messages)==1
    a.state['done']['abc_2026-12-27']=True
    a.state['done']['due_2026-12-24']=True
    a.state['digest']=''
    a.send_preview(t.replace(day=27,hour=21))
    assert len(messages)==1
    a.state['digest']='18:30'
    a.send_preview(t.replace(day=27,hour=20))
    assert len(messages)==2 and 'DSA Monday' in messages[1] and 'Book tickets' not in messages[1]
    a.send_preview(t.replace(day=31,hour=20))
    assert '01 January' in messages[-1]
    a.tick(t.replace(day=27,hour=7,minute=30))
    assert 'LeetCode Weekly' in messages[-1]
    print('Preview, restart, overdue and same-day tests passed')
    a.now=lambda:t
    cc={'future_contests':[{'contest_code':'START271','contest_name':'Starters 271','contest_start_date_iso':'2026-12-30T20:00:00+05:30'}]}
    lc={'data':{'allContests':[{'title':'Weekly Contest 534','titleSlug':'weekly-contest-534','startTime':int(a.dt.datetime(2026,12,27,2,30,tzinfo=a.dt.timezone.utc).timestamp())}]}}
    for site,obj in zip(a.SITES,[cc,lc]):
        a.reconcile(site,a.parse_feed(site,obj,t),t)
        a.reconcile(site,a.parse_feed(site,obj,t),t)
    assert len(a.state['contests'])==2
    text=a.preview(t.date())
    assert 'Weekly Contest 534' in text and 'check 8' not in text and '08:00 · LeetCode ·' in text
    messages.clear()
    for at in (t.replace(day=27,minute=30),t.replace(day=27,hour=8)):
        a.tick(at);a.tick(at)
    assert len([x for x in messages if 'Weekly Contest 534' in x])==2
    cc['future_contests'][0]['contest_start_date_iso']='2026-12-30T21:00:00+05:30'
    a.reconcile('CodeChef',a.parse_feed('CodeChef',cc,t),t)
    assert len(a.state['contests'])==2
    a.tick(t.replace(day=30,hour=19,minute=30))
    assert all('Starters' not in x for x in messages)
    a.tick(t.replace(day=30,hour=20,minute=30))
    assert '21:00' in messages[-1]
    a.state=a.json.loads(a.file.read_text())
    a.fetch_feed=lambda site,t: (_ for _ in ()).throw(TimeoutError())
    a.sync_once()
    assert len(a.state['contests'])==2 and a.state['feeds']['CodeChef']['error']=='TimeoutError'
    a.reconcile('CodeChef',{},t)
    assert len(a.state['contests'])==1
    print('Contest scheduling, updates, cancellation, retries and deduplication passed')
    # Exercise the bot locally, without any Telegram connection.
    sent=[]
    a.telegram=lambda method,**args:sent.append((method,args))
    a.chat='12345'
    a.send=real_send
    a.notify=real_notify
    def message(i,txt,who=12345,room='private'):
        return {'update_id':i,'message':{'text':txt,'from':{'id':who},'chat':{'id':12345,'type':room}}}
    a.handle_update(message(1,'/todo Fake',2),t)
    a.handle_update(message(2,'/todo Fake',room='group'),t)
    assert not sent
    a.handle_update(message(3,'/todo Prepare slides'),t)
    a.handle_update(message(3,'/todo Prepare slides'),t)
    assert len(sent)==1
    payload=sent[-1][1]['reply_markup']['inline_keyboard'][0]
    assert all(len(x['callback_data'])<=64 for x in payload)
    task=next(k for k,e in a.state['events'].items() if e[0]=='Prepare slides')
    key=task+'_2026-12-26'
    def press(action,who):
        a.handle_update({'callback_query':{'from':{'id':who},'id':'q','data':action,'message':{
            'chat':{'type':'private','id':12345},'message_id':3}}},t)
    press(payload[1]['callback_data'],5)
    assert key not in a.state['later']
    press(payload[1]['callback_data'],12345)
    assert a.state['later'][key]=='2026-12-26T07:15:00'
    press(payload[0]['callback_data'],12345)
    assert key not in a.state['done']
    a.state=a.json.loads(a.file.read_text())
    a.tick(t.replace(minute=15))
    assert 'Prepare slides' in sent[-1][1]['text'] and key not in a.state['later']
    press(sent[-1][1]['reply_markup']['inline_keyboard'][0][0]['callback_data'],12345)
    assert a.state['done'][key]
    for command in ['/today','/tomorrow','/todo','/server']:
        a.handle_update(message(4,command),t)
        assert sent[-1][0]=='sendMessage'
    contest=next(iter(a.state['contests']))
    ref=contest+'_2026-12-27'
    a.apply_button(a.buttons(ref)[0][1]['callback_data'],t.replace(day=27,hour=7,minute=30))
    a.tick(t.replace(day=27,hour=7,minute=45))
    assert 'Weekly Contest' in sent[-1][1]['text']
    print('Telegram command, owner, snooze, restart and Done tests passed')
    cc=a.parse_profile('CodeChef','<div class="rating-number">1459</div><script>var userDailySubmissionsStats = [{"date":"2026-12-26","value":2},{"date":"2026-12-25","value":1}];</script>')
    lc=a.parse_profile('LeetCode',a.json.dumps({'data':{'matchedUser':{'userCalendar':{'submissionCalendar':'{"1798156800": 4}'}},'userContestRanking':{'rating':1623.8}}}))
    assert cc['rating']==1459 and lc['rating']==1624 and sum(lc['counts'].values())==4
    a.set_profiles(dict(CodeChef='chef',LeetCode='leet'))
    a.fetch_profile=lambda site,handle: cc if site=='CodeChef' else lc
    a.refresh_profiles()
    assert a.profile_data()['profiles']['CodeChef']['streak']==2
    a.fetch_profile=lambda *args: (_ for _ in ()).throw(TimeoutError())
    a.refresh_profiles()
    assert a.state['profiles']['CodeChef']['error'] and a.state['profiles']['CodeChef']['rating']==1459
    for bad in ['../settings','/root','..','in\nject','a\\b','', '.upload-xx']:
        assert not a.valid_name(bad)
    assert a.valid_name('Lecture 4 – Telugu.pdf')
    print('Public profile parsing, streaks, cache and filename tests passed')

    due=t.replace(day=27,hour=8,minute=0)
    a.state['sent'].pop(contest+':2026-12-27T08:00:0',None)
    a.state['later'][ref]=due.replace(second=50).isoformat()
    before=len(sent)
    a.tick(due)
    a.tick(due.replace(minute=1))
    assert len(sent)==before+1 and ref not in a.state['later']
    print('Overlapping snooze and contest start test passed')
    a.now=lambda: t
    uid='abba'*8
    record={'name':'Buy milk','date':str(t.date()),'times':'12:30','status':'Planned','minutes':30,'note':'Private note','tag':'Home','shared':False}
    def change(old,new,op):
        return a.desk_write(dict(action='change',op=dict(kind='task',id=op*32,uid=uid,before=old,after=new)))
    change(None,record,'a')
    assert 'Buy milk' not in a.json.dumps(a.public_data(False))
    change(None,record,'a')
    assert a.task_record(uid)==record
    assert 'Buy milk' in a.json.dumps(a.public_data(True))
    shared=dict(record,shared=True)
    change(record,shared,'b')
    public=a.json.dumps(a.public_data(False))
    assert 'Buy milk' in public and 'Private note' not in public and 'Home' not in public
    try:
        change(record,dict(record,name='Write collision'),'c')
        raise AssertionError('expected conflict')
    except a.DeskConflict: pass
    assert a.task_record(uid)==shared
    change(shared,None,'d')
    change(shared,None,'d')
    assert uid not in a.state['events']
    a.desk_write(dict(action='newLink'))
    assert a.state['deskLink'] not in a.json.dumps(a.snapshot())
    a.desk_write(dict(action='revoke'))
    assert 'deskLink' not in a.state
    print('Planner sync, conflict, privacy and link tests passed')

    for site in ('Codeforces','AtCoder'):
        assert a.set_profiles(dict(action='connect',site=site,handle='learner_22'))
    cf=a.cf_stats({'status':'OK','result':[dict(rating=1222,maxRating=1404)]},
        {'status':'OK','result':[dict(creationTimeSeconds=int(t.replace(tzinfo=a.IST).timestamp()),verdict='OK',problem={'contestId':706,'index':'B'})]})
    at=a.atcoder_stats([dict(IsRated=True,EndTime='2026-12-26',NewRating=700),dict(IsRated=True,EndTime='2026-09-01',NewRating=710),dict(IsRated=False,EndTime='2026-12-26',NewRating=999)])
    assert at=={'rating':700,'peak':710,'contestCount':2,'counts':None}
    assert cf['accepted']==['706/B'] and cf['counts']=={'2026-12-26':1}
    a.fetch_profile=lambda site,handle: {'CodeChef':cc,'LeetCode':lc,'Codeforces':cf,'AtCoder':at}[site]
    a.refresh_profiles()
    profiles=a.profile_data()['profiles']
    assert len(profiles)==4 and profiles['Codeforces']['streak']==1 and 'streak' not in profiles['AtCoder']
    assert a.set_profiles(dict(action='link',label='Practice',url='https://example.org/u/user'))
    lid=next(iter(a.state['profileLinks']))
    a.set_profiles(dict(action='link',id=lid,label='New',url='https://example.org/profile'))
    assert a.profile_data()['links'][lid]['label']=='New'
    for url in ['javascript:alert(1)','http://example.org','https://example.org@host.net','https://bad.net/\nfoo']:
        try:
            a.set_profiles(dict(action='link',label='Bad',url=url))
            raise AssertionError('Unsafe link')
        except ValueError:pass
    assert 'example.org' not in a.json.dumps(a.public_data(True))
    assert a.set_profiles(dict(action='unlink',id=lid))
    assert not a.state['profileLinks']
    assert a.progress(t.date())['week']==1
    a.state['lcDaily']=dict(title='Hard challenge',day=str(t.date()))
    assert set(a.todays_picks(t.date()))==set(a.SITES)
    sent.clear()
    a.handle_update(message(10,'/practice',who=5),t)
    assert not sent
    a.handle_update(message(11,'/practice'),t)
    assert all(v['url'] in str(sent[0][1]['reply_markup']) for v in a.snapshot()['picks'].values())
    assert 'example.org' not in sent[0][1]['text']
    a.state['done'].pop('0_2026-12-26',None)
    a.state['sent'].clear()
    sent.clear()
    a.tick(t)
    a.tick(t)
    assert len(sent)==1
    first=sent[0][1]
    assert 'codeforces.com/problemset/' not in first['text'] and 'atcoder.jp/contests/' not in first['text']
    button=first['reply_markup']['inline_keyboard'][0][0]
    assert button['url']==a.snapshot()['picks']['CodeChef']['url']
    assert 'callback_data' in first['reply_markup']['inline_keyboard'][1][0]
    a.tick(t.replace(hour=13))
    assert button['url'] in sent[-1][1]['text'] and 'atcoder.jp' not in sent[-1][1]['text']
    assert 'picks' not in a.json.dumps(a.public_data(True))
    a.set_profiles(dict(action='disconnect',site='AtCoder'))
    assert 'AtCoder' not in a.profile_data()['profiles'] and 'Codeforces' in a.profile_data()['profiles']
    print('Profiles, custom links, daily recommendations and Telegram delivery logic passed')


    from pathlib import Path
    os.chdir(Path(a.__file__).parent)
    markup=Path('desk.html').read_text()
    assert '<aside' not in markup and 'id=rail' not in markup
    assert 'id=tabs' not in markup and '<header><b>' not in markup
    assert 'Previous day' in markup and 'Weekly schedule' in markup
    assert '<nav>' in markup and 'aria-current=page' in markup
    assert 'v0967-1' in Path('sw.js').read_text() and '/desk/state' not in Path('sw.js').read_text()
    assert a.json.loads(Path('app.webmanifest').read_text())['scope']=='/'
    print('To-do layout and offline cache checks passed')

    def reject(fn):
        try:fn()
        except ValueError:return
        raise AssertionError('Unexpected acceptance')
    with tempfile.TemporaryDirectory() as sandbox:
        prior=os.getcwd()
        os.chdir(sandbox)
        original=(a.docker,a.dangling,a.command,a.RESERVE,a.vault)
        try:
            a.vault=Path('files')
            a.vault.mkdir();(a.vault/'Photos').mkdir()
            a.RESERVE=0
            req=dict(uid='c'*32,folder='Photos',name='example.bin',size=a.CHUNK+1,offset=0)
            first=b'z'*a.CHUNK
            assert a.chunk_upload(req,first)['offset']==len(first)
            assert a.chunk_upload(req,first)['offset']==len(first)
            reject(lambda:a.chunk_upload(req,b'a'*a.CHUNK))
            req['offset']=a.CHUNK
            assert a.chunk_upload(req,b'!')['done']
            assert a.chunk_upload(req,b'!')['done']
            assert (a.vault/'Photos/example.bin').read_bytes()==first+b'!'
            assert a.file_list('Photos')['files'][0]['size']==a.CHUNK+1
            reject(lambda:a.library_folder('../other',True))
            reject(lambda:a.chunk_upload(dict(req,uid='a'*32,offset=0),first))
            (a.vault/'escape').symlink_to('..')
            reject(lambda:a.library_folder('escape'))
            old=a.vault/'.parts'/('e'*32);old.touch();os.utime(old,(1,1));a.expire_parts();assert not old.exists()
            clock=a.dt.datetime(2026,12,27,9,20,tzinfo=a.dt.timezone.utc)
            label,epoch=a.cron_info('0 3 * * *',clock)
            assert label=='Every day at 3:00 AM' and epoch==int(clock.replace(day=28,hour=3,minute=0).timestamp())
            assert a.cron_info('*/5 * * * *',clock)[1]==int(clock.timestamp())+300
            assert a.cron_info('0 3 * * Mon',clock)[1]==epoch
            a.command=lambda *args:'Id=foo.timer\nTimersCalendar={ OnCalendar=*-*-* 03:00:00 ; next_elapse=test }\n'
            assert a.timer_labels([], [dict(unit='foo.timer')])['foo.timer']==label
            assert 'id=transfers' in markup and 'router' in markup
            uid='sha256:'+'f'*64
            images={uid:9800};invocations=[]
            a.dangling=lambda:dict(images)
            a.docker=lambda *args,**kwargs:invocations.append(args) or 'OK'
            def preview9():
                p=a.prune(dict(action='preview'))
                return dict(action='apply',ticket=p['ticket'],confirm=a.machine)
            reject(lambda:a.prune(dict(action='apply',confirm=a.machine)))
            reject(lambda:a.prune(dict(preview9(),confirm='wrong-'+a.machine)))
            ticket=preview9();images.clear();reject(lambda:a.prune(ticket))
            assert not invocations
            images[uid]=9800
            ticket=preview9()
            assert a.prune(ticket)['removed']==1 and invocations==[('image','rm','--no-prune',uid)]
            reject(lambda:a.prune(ticket))
        finally:
            a.docker,a.dangling,a.command,a.RESERVE,a.vault=original
            os.chdir(prior)
    print('Transfers, schedules, folder isolation and simulated prune safeguards passed')

    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd()
        os.chdir(scratch)
        try:
            start=a.dt.datetime(2026,12,30,23,45)
            def at(m):return start+a.dt.timedelta(minutes=m)
            a.now=lambda:at(-60)
            a.state.update(events={},todos={},done={},sent={},later={},status={},buttons={},contestChoices={},contests={},profiles={},feeds={})
            notes=[]
            a.send=lambda msg,keyboard=None:notes.append((msg,keyboard))
            a.notify=real_notify
            feed={'future_contests':[dict(contest_name='Starters',contest_code='START271',contest_start_date_iso=start.isoformat(),contest_end_date_iso=at(120).isoformat())]}
            fresh=a.parse_feed('CodeChef',feed,at(-60))
            a.reconcile('CodeChef',fresh,at(-60))
            uid,c=next(iter(fresh.items()))
            assert c['end']==at(120).isoformat(timespec='minutes')
            a.tick(at(-30));a.tick(at(-29))
            assert len(notes)==1 and 'Would you like me to remind you' in notes[0][0]
            skip=notes[0][1][0][1]['callback_data']
            press(skip,5)
            assert not a.contest_choice(uid,c)
            assert 'muted' in a.apply_button(skip,at(-25))
            assert 'Starters' not in a.preview(start.date()-a.dt.timedelta(days=1))
            for m in (0,30,90):a.tick(at(m))
            assert len(notes)==1
            a.state['contestChoices'].clear()
            for m in (0,30,90,120):
                a.tick(at(m))
                a.state=a.json.loads(a.file.read_text())
                a.tick(at(m))
            assert len(notes)==4 and all(word in notes[i][0] for i,word in enumerate(('Would you like me to remind you','has started','started 30','30 minutes left')))
            a.state['sent'].clear()
            a.tick(at(-30))
            assert 'remind you' in a.apply_button(notes[-1][1][0][0]['callback_data'],at(-28))
            a.tick(at(0))
            assert 'stopped' in a.apply_button(notes[-1][1][0][0]['callback_data'],at(2))
            a.tick(at(30));a.tick(at(90))
            assert len(notes)==6 and a.contest_choice(uid,c)=='playing'
            slug='weekly-contest-534'
            epoch=int(start.replace(tzinfo=a.IST).timestamp())
            lc=a.parse_feed('LeetCode',{'data':{'allContests':[dict(title='Weekly',titleSlug=slug,startTime=epoch,duration=3600)]}},at(-60))
            lid,l=next(iter(lc.items()))
            assert len(list(a.contest_alerts(lid,l,at(30))))==1
            assert not list(a.contest_alerts(lid,l,at(60)))
            assert not list(a.contest_alerts(lid,{k:v for k,v in l.items() if k!='end'},at(90)))
            print('Contest interest, mute, restart, midnight and coincident alert checks passed')
            a.read_public_json=lambda url:dict(questions=[dict(title_slug='jump')])
            ac,tries=a.leet_submissions(dict(recentSubmissionList=[dict(titleSlug='jump',timestamp=epoch+60,statusDisplay='Wrong Answer')],recentAcSubmissionList=[dict(titleSlug='other',timestamp=epoch-5)]))
            assert ac==['other'] and a.detect_contests('LeetCode',lc,tries,at(30))==[lid]
            assert not a.detect_contests('LeetCode',lc,[('jump',epoch-1),('other',epoch+2)],at(30))
            ac,tries=a.chef_submissions('<tr><td><a href="/START271B/problems/ABC">ABC</a></td><td>WA</td></tr><tr><td><a href="/problems/JOHNY">JOHNY</a></td><td><span title="correct answer"></span></td></tr>')
            assert ac==['JOHNY'] and a.detect_contests('CodeChef',fresh,tries,at(2))==[uid]
            day=start.date()
            p=a.state['profiles']['CodeChef']=dict(handle='example')
            a.state.pop('training92',None)
            v=a.progress(day)['current']
            ac=[v['code']]
            p['baseline92']=[]
            a.state['contestChoices'].clear()
            a.now=lambda:at(2)
            a.activity_for=lambda *_:(ac,tries)
            a.sync_activity('CodeChef','example')
            p['recentAC']=[]
            assert a.progress(day)['today'][0]['source']=='Accepted' and a.contest_choice(uid,c)=='playing'
            print('Exact problem match and contest-specific attempt suppression passed')
            a.vault=Path('testvault');a.vault.mkdir()
            for name in ('Photos','Work'):a.edit_folder(dict(action='create',name=name,folder=''))
            (a.vault/'Photos/a.txt').write_text('ok')
            (a.vault/'Photos/2026').mkdir()
            info=dict(folder='',directory=True,**a.file_list('')['folders'][0])
            reject(lambda:a.edit_folder(dict(info,action='rename',new='Work')))
            reject(lambda:a.edit_folder(dict(info,action='move',to='Photos/2026')))
            reject(lambda:a.edit_folder(dict(info,action='rmdir')))
            reject(lambda:a.library_folder('Work/../Photos'))
            a.edit_folder(dict(info,action='move',to='Work'))
            assert (a.vault/'Work/Photos/a.txt').read_text()=='ok'
            print('Nested folder move, collision, traversal and nonempty folder checks passed')
        finally:
            os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd()
        os.chdir(scratch)
        try:
            a.state.update(profiles={},events={},contests={},todos={},sent={},later={},done={})
            a.state.pop('training92',None)
            base=start.date()
            a.now=lambda:start
            notes.clear()
            a.handle_update(message(811,'/practice'),start)
            old=notes[-1][1][1][0]['callback_data']
            def tap(who,action):
                a.handle_update(dict(callback_query=dict(id='test',data=action,message={'chat':{'id':12345,'type':'private'}},**{'from':{'id':who}})),start)
            tap(8,old)
            assert not a.progress(base)['today']
            tap(12345,old)
            assert len(notes)==2 and len(a.progress(base)['today'])==1
            tap(12345,old)
            assert len(notes)==2 and len(a.progress(base)['today'])==1
            prev=a.progress(base)['today'][0]
            a.edit_profile(dict(action='undo',id=prev['id']))
            assert a.progress(base)['current']['url']==prev['url'] and not a.progress(base)['today']
            tap(12345,old)
            assert not a.progress(base)['today']
            swapped=a.step('swap',a.progress(base)['current']['id'],base)
            assert swapped['url']!=prev['url']
            a.state=a.json.loads(a.file.read_text())
            assert a.progress(base)['current']==swapped
            prof=a.state['profiles']['CodeChef']={'handle':'test','recentAC':[swapped['code']]}
            a.learn_from_activity('CodeChef',prof,base,prof['recentAC'])
            assert not a.progress(base)['today']
            question=a.progress(base)['current']
            assert question['url']==swapped['url'] and question['unverified']
            question=a.step('swap',question['id'],base)
            assert question['url']!=swapped['url']
            prof['recentAC']=[question['code']]
            a.learn_from_activity('CodeChef',prof,base,prof['recentAC'])
            a.learn_from_activity('CodeChef',prof,base,prof['recentAC'])
            assert len(a.progress(base)['today'])==1
            a.token='mock'
            a.deliver_next();a.deliver_next()
            assert len(notes)==3 and a.progress(base)['current']['url'] in notes[-1][0]
            a.token=None
            assert a.progress(base+a.dt.timedelta(days=29))['week']==1
            print('Telegram owner checks, next problem, deduplication, manual undo and missed days passed')
            a.state.pop('training92')
            a.state['profiles']={}
            counts={}
            real_save=a.save
            a.save=lambda:None
            try:
                for i in range(168):
                    day=base+a.dt.timedelta(days=i)
                    week=i//7+1
                    assert not a.progress(day)['today']
                    assert a.progress(day)['week']==week
                    solved=set()
                    for slot in range(3):
                        v=a.progress(day)['current']
                        assert v and v['url'] not in solved and v['level']!='Hard'
                        if week<=4:assert v['site']==('LeetCode' if slot==2 else 'CodeChef')
                        if 5<=week<=10:counts[v['level']]=counts.get(v['level'],0)+1
                        solved.add(v['url'])
                        a.step('Manual',v['id'],day)
                        reject(lambda:a.step('Manual',v['id'],day))
                    assert len(a.progress(day)['today'])==3 and a.progress(day)['current']['url'] not in solved
                assert counts=={'Easy':84,'Medium':36,'Supplement':6},counts
                assert a.state['training92']['total']==504
                assert a.progress(day+a.dt.timedelta(days=1))['week']==24
                print('24 weeks, 504 practice slots, IST rollover and 70/30 phase 2 passed')
            finally:a.save=real_save
        finally:os.chdir(prior)

    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd()
        os.chdir(scratch)
        try:
            a.state.pop('training92',None)
            a.state['profiles']={'CodeChef':{'handle':'demo'}}
            t=a.dt.datetime(2026,12,27,13,45,0)
            a.now=lambda:t
            day=t.date()
            plan=a.training(day)
            a.step('Manual',plan['current']['id'],day)
            q=plan['current']
            assert q['code']=='AVGPROBLEM'
            q.pop('issued') # upgrade from v0.9.2 with a recommendation already in progress
            def recent(stamp,verdict,number=1):
                return a.chef_submissions(f"""<table><tr><td><span title='{stamp}'>today</span></td>
                   <td><a href = '/practice/course/logical-problems/DIFF800/problems/AVGPROBLEM'>Greater Average</a></td>
                   <td><span data-original-title='{verdict}'></span></td>
                   <td><a href='/viewsolution/{number}'>View</a></td></tr></table>""")
            def check(stamp,verdict):
                a.last_checks.clear()
                a.activity_for=lambda *_:recent(stamp,verdict)
                return a.check_current(q['id'])['status']
            assert check('2026-12-27 13:44:00','Wrong Answer')=='waiting'
            assert check('2026-12-27 13:44:01','Partially correct')=='waiting'
            assert check('2026-12-26 13:44:00','Correct Answer')=='waiting'
            assert len(plan['today'])==1
            assert check('2026-12-27 13:44:00','Correct Answer')=='accepted'
            assert a.check_current(q['id'])['status']=='changed'
            assert plan['today'][1]['source']=='Accepted' and len(plan['today'])==2
            assert plan['current']['code']!='AVGPROBLEM'
            reject(lambda:a.chef_submissions('<html>Service unavailable</html>'))
            a.activity_for=lambda *_:(_ for _ in ()).throw(TimeoutError())
            a.state['profiles']['LeetCode']=dict(handle='learner')
            assert a.check_current(plan['current']['id'])['status']=='unavailable'
            assert len(plan['today'])==2
            a.state.pop('training92')
            a.state['profiles']={'CodeChef':{'handle':'demo'}}
            plan=a.training(day)
            a.step('Manual',plan['current']['id'],day)
            q=plan['current']
            q['review']=True
            for sub,expected in [(42,'waiting'),(42,'waiting'),(43,'accepted')]:
                a.last_checks.clear()
                a.activity_for=lambda *_:recent('','AC',sub)
                assert a.check_current(q['id'])['status']==expected
            assert len(plan['today'])==2
            a.state['profiles']['LeetCode']=dict(handle='learner')
            plan['week']=5;plan['count']=0
            plan['current']=a.choose_next(plan)
            current=plan['current']
            stamp=current['issued']
            for ts,expected in [(stamp-3600,'waiting'),(stamp,'accepted')]:
                a.last_checks.clear()
                a.activity_for=lambda *_:a.leet_submissions({'recentAcSubmissionList':[{'titleSlug':current['code'],'timestamp':ts}]})
                assert a.check_current(current['id'])['status']==expected
            assert len(plan['today'])==3
            print('Submission checks passed for first sync, old results, review, retries and duplicate prevention')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        import zipfile,hashlib
        prior=os.getcwd()
        os.chdir(scratch)
        try:
            a.vault=Path('files')
            a.RESERVE=0
            a.vault.mkdir()
            for name in ['one.txt','two.txt']:(a.vault/name).write_text(name)
            (a.vault/'Lab').mkdir()
            group=dict(items=a.file_list('')['files'],folder='')
            def do93(op,**opts):return a.batch93(dict(group,action=op,**opts))
            do93('copy',to='Lab')
            reject(lambda:do93('copy',to='Lab'))
            reject(lambda:do93('move',to='..'))
            assert len(a.file_list('Lab')['files'])==2
            do93('zip',name='bundle.zip')
            def expand93(name):
                x=next(f for f in a.file_list('')['files'] if f['name']==name)
                a.batch93(dict(folder='',items=[x],action='unzip',name='Unpacked'))
            for i,name in enumerate(['../escape','/escape','a\\b','.hidden','link']):
                with zipfile.ZipFile(a.vault/'bad.zip','w') as z:
                    x=zipfile.ZipInfo(name)
                    if name=='link':x.external_attr=0o120777<<16
                    z.writestr(x,'unsafe')
                reject(lambda:expand93('bad.zip'))
                assert not (a.vault/'Unpacked').exists()
            expand93('bundle.zip')
            assert (a.vault/'Unpacked/one.txt').read_text()=='one.txt'
            def share93(pw=''):return do93('share',hours=1,limit=1,password=pw)['token']
            one=a.batch93(dict(group,items=group['items'][:1],action='share',hours=1,limit=1,password=''))['token']
            from concurrent.futures import ThreadPoolExecutor
            def simultaneous(_):
                try:raw,name,size=a.claim93(one,'')
                except ValueError:return False
                with raw:assert raw.read()==name.encode()
                return True
            with ThreadPoolExecutor(2) as workers:assert sum(workers.map(simultaneous,[1,2]))==1
            token93=share93('eight888')
            reject(lambda:a.claim93(token93,'incorrect'))
            assert a.shares93()[0]['left']==1
            stream,name,size=a.claim93(token93,'eight888')
            with stream,zipfile.ZipFile(stream) as z:assert set(z.namelist())=={'one.txt','two.txt'}
            reject(lambda:a.claim93(token93,'eight888'))
            token93=share93()
            a.shares93(a.shares93()[0]['id'])
            reject(lambda:a.claim93(token93,''))
            token93=share93()
            k=a.shares93()[0]['id']
            p=a.shareRoot93/(k+'.json')
            a.save93(k,dict(a.json.loads(p.read_text()),expires=0))
            reject(lambda:a.claim93(token93,''))
            assert a.shares93()==[]
            token93=share93()
            do93('rename',name='Task')
            assert (a.vault/'Task-01.txt').exists()
            try:a.claim93(token93,'')
            except (ValueError,FileNotFoundError):pass
            else:raise AssertionError('Old source still downloadable')
            upload=dict(uid='a'*32,name='large.bin',folder='',size=a.CHUNK+1,offset=0)
            data93=b'a'*a.CHUNK
            a.chunk_upload(upload,data93)
            assert a.resume93(upload)['hashes']==[hashlib.sha256(data93).hexdigest()]
            a.chunk_upload(dict(upload,offset=a.CHUNK),b'b')
            assert a.resume93(upload)['done']
            print('Batch operations, ZIP isolation, private links, password, limits, expiry, revocation and resuming passed')
        finally:os.chdir(prior)



    with tempfile.TemporaryDirectory() as td:
        prior=os.getcwd()
        os.chdir(td)
        try:
            day=a.dt.datetime(2026,12,27,14,10)
            a.now=lambda:day
            a.state=dict(contests={},contestChoices={},events={},todos={},done={},profiles={},later={},status={},sent={},buttons={},feeds={},digest='20:00')
            a.chat='12345'
            a.send=real_send
            a.notify=real_notify
            replies=[]
            def fake(method,**kwargs):
                replies.append((method,kwargs))
                return dict(message_id=len(replies))
            a.telegram=fake
            task='Remind me tomorrow at 6 pm to bring vegetables'
            for who in (4,12345,12345):a.handle_update(message(901,task,who),day)
            assert len(replies)==1 and len(a.state['todos'])==1
            assert list(a.state['events'].values())==[['bring vegetables','2026-12-28','18:00',0]]
            a.handle_update(message(902,'What’s next?'),day)
            assert 'bring vegetables' in replies[-1][1]['text']
            for i,text in enumerate(['Remind me today at 10 am to call','Remind me tomorrow at 8 to call','Remind me tomorrow at 14 pm to run','Remind me to buy milk']):
                a.handle_update(message(903+i,text),day)
            assert len(a.state['todos'])==1
            assert a.phrase931('Remind me to test tomorrow at 12 am',day)[2].hour==0
            a.handle_update(message(932,'Add Bring notes to my list'),day)
            assert len(a.state['todos'])==2
            a.handle_update(message(939,'Remind me in 15 minutes to call home'),day)
            assert len(a.state['todos'])==3
            a.tick(day+a.dt.timedelta(minutes=15))
            assert 'call home' in replies[-1][1]['text']
            uid='lc-111'
            site='LeetCode'
            c=dict(title='Weekly Test',site=site,start='2026-12-27T14:40',url='https://leetcode.com/contest/test/')
            a.state['contests'][uid]=c
            a.tick(day)
            yes=replies[-1][1]['reply_markup']['inline_keyboard'][0][0]['callback_data']
            a.choose_contest(uid,c,'skip')
            a.settle931()
            assert replies[-1][0]=='editMessageText' and 'skipping' in replies[-1][1]['text']
            a.state=a.json.loads(a.file.read_text())
            assert a.apply_button(yes,day)=='Already used or expired.'
            assert 'Weekly Test' not in str(a.summary_lines('/today',day))+str(a.public_data(True))+str(a.summary_lines('/next',day))
            a.reconcile(site,{},day)
            moved=dict(c,start='2026-12-28T08:00')
            a.reconcile(site,{uid:moved},day)
            assert a.contest_choice(uid,moved)=='skip' and 'Weekly Test' not in a.preview(day.date())
            assert not list(a.contest_alerts(uid,moved,a.dt.datetime(2026,12,28,8)))
            a.choose_contest(uid,moved,'yes')
            assert 'Weekly Test' in a.preview(day.date())
            assert a.suppressed931(uid,a.dt.datetime(2026,12,28,10))
            print('Natural requests, owner checks, IST, duplicate prevention, skipped contests and Telegram prompt cleanup passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            a.state=dict(contests={},contestChoices={},events={'0':['CodeChef practice','2026-01-01','07:00,13:00,20:00',1],'1':['LeetCode daily','2026-01-01','08:00',1]},todos={},done={},profiles={},later={},status={},sent={},buttons={},feeds={},digest='20:00')
            a.now=lambda:t
            t=a.dt.datetime(2026,12,28,19);d=t.date()
            def slots():return sorted(x for r in a.agenda(d) for x in r[0].split(','))
            assert slots()==['19:00','21:00','22:00'],slots()
            assert a.night94(t.replace(hour=23,minute=30)) and not a.night94(t.replace(hour=7))
            assert 'attending' in a.brain94(t,'half day')
            assert 'morning classes' in a.brain94(t,'morning only')
            assert a.day94(d)[0]=='am'
            a.brain94(t,'college ki vellatledu');assert '09:00' in slots()
            a.day_set94(d,'auto')
            a.brain94(t,'going to the mall until 9 pm');assert '19:00' not in slots()
            a.brain94(t,'home');assert '19:00' not in slots()
            a.day_set94(d,'auto')
            a.brain94(t,'/shop apples, milk');a.brain94(t,'also pears')
            assert 'pears' in a.brain94(t,'/bought milk') and a.state['shopping94']==['apples','pears']
            a.brain94(t,'/journal Testing today');assert 'Testing today' in a.brain94(t,'/journal')
            a.brain94(t,'/habit Walk');assert '1 day' in a.brain94(t,'/habit Walk')
            assert 'Testing today' not in str(a.snapshot())+str(a.public_data(True))
            a.brain94(t,'/focus 25');assert a.pause94(t);a.brain94(t,'/resume')
            a.send=lambda text,rows=None: notes.append((text,rows))
            notes.clear();a.tick(t);a.tick(t)
            assert len(notes)==1,notes
            old=notes[-1][1][-1][-1]['callback_data']
            assert '19:30' in a.apply_button(old,t)
            assert 'expired' in a.apply_button(old,t)
            a.state=a.json.loads(a.file.read_text())
            t=t.replace(minute=30);a.tick(t);a.tick(t)
            assert len(notes)==2 and 'promised' in notes[-1][0] and not a.state['later'],notes
            t=t.replace(hour=21,minute=0);a.tick(t)
            assert len(notes)==2
            original=a.progress(d)['current']
            a.brain94(t,'too hard');assert a.progress(d)['current']['id']!=original['id']
            a.brain94(t,'/retry');assert a.progress(d)['current']['url']==original['url']
            a.step('Manual',a.progress(d)['current']['id'],d)
            a.step('Manual',a.progress(d)['current']['id'],d)
            assert a.progress(d)['current']['site']=='LeetCode'
            a.step('Manual',a.progress(d)['current']['id'],d)
            t=t.replace(hour=22);a.tick(t);assert len(notes)==2
            assert not list(a.schedule931(d))
            assert a.intent94('unknown',t)=='/unknown'
            print('Practice mix, IST, travel, focus, shopping, journal, snooze after restart, easier and retry passed')
            a.vault.mkdir();path=a.vault/'M.Tech';path.mkdir()
            f=path/'Week 1.txt';f.write_text('lesson')
            assert a.find94({'text':'week'})['rows'][0]['folder']=='M.Tech'
            item=a.file_list('M.Tech')['files'][0]
            link=a.batch93(dict(action='share',items=[item],folder='M.Tech',limit=0,password='',hours=0))
            for _ in range(2):
                fp,name,n=a.claim93(link['token'],'')
                with fp:assert fp.read()==b'lesson'
            directory=dict(a.file_list('')['folders'][0],dir=True)
            ids=a.trash94(dict(action='trash',items=[directory],folder=''))['ids']
            assert not path.exists() and not a.shares93()
            path.mkdir()
            reject(lambda:a.trash94(dict(action='restore',ids=ids)))
            path.rmdir();a.trash94(dict(action='restore',ids=ids));assert f.read_text()=='lesson'
            reject(lambda:a.trash94(dict(action='trash',items=[dict(name='../app.py',id='bad')],folder='')))
            ids=a.trash94(dict(action='trash',items=[item],folder='M.Tech'))['ids']
            assert len(a.trash94(dict(action='expire')))==1
            meta=a.bin94/ids[0]/'meta'
            m=a.json.loads(meta.read_text());m['at']-=31*86400;meta.write_text(a.json.dumps(m))
            assert not a.trash94(dict(action='expire'))
            print('Optional caps, share revocation, nested trash, conflict-safe restore, search and expiry passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            import io
            from unittest.mock import patch
            t=t.replace(hour=23,minute=45)
            a.state['todos']['abc']={}
            a.state['events']['abc']=['Read notes',str(t.date()),'23:55',0]
            notes.clear();a.deferred94(t)
            t=(t+a.dt.timedelta(days=1)).replace(hour=7,minute=0)
            a.deferred94(t);a.deferred94(t)
            assert len(notes)==1 and 'Read notes' in notes[0][0]
            with patch.object(a,'key94',return_value='unit-test'),patch.object(a.urllib.request,'build_opener') as http:
                a.state['prefs94']={'ai':True,'keyHash95':a.hashlib.sha256(b'unit-test').hexdigest()}
                assert a.intent94('password test',t)=='/unknown' and not http.called
                def ask(label):
                    a.state.pop('groq94',None)
                    http.return_value.open.return_value=io.BytesIO(a.json.dumps(dict(choices=[dict(message=dict(content=label))])).encode())
                    return a.intent94('What can I get started on',t)
                assert ask('next')=='/next'
                raw=http.return_value.open.call_args.args[0].data
                assert b'Testing today' not in raw and b'Read notes' not in raw
                assert ask('delete all tasks')=='/unknown'
                http.return_value.open.side_effect=TimeoutError()
                assert ask('today')=='/unknown'
                assert a.state['groq94']['next']>a.time.time()+1500
            print('Quiet-hours catch-up and simulated language provider isolation, allowlist and outage fallback passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            a.state['events'].update(tea=['Tea',str(t.date()),'09:00',0],books=['Buy books',str(t.date()),'09:00',0])
            a.state['todos'].update(tea={},books={})
            a.send=real_send
            replies.clear()
            for name in ('tea','books'):a.send(name,a.buttons(name+'_'+str(t.date())))
            incoming=message(950,'30 mins')
            incoming['message']['reply_to_message']={'message_id':1}
            a.handle_update(incoming,t)
            assert a.state['later']['tea_'+str(t.date())]==(t+a.dt.timedelta(minutes=30)).isoformat()
            assert 'books_'+str(t.date()) not in a.state['later']
            print('Reply-specific Telegram postponement passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            a.state=dict(events={},profiles={},contests={},todos={},later={},sent={},done={},status={},feeds={},buttons={})
            d=t.date()
            a.now=lambda:t
            first=a.training(d)['current']
            picks=a.todays_picks(d)
            assert len(picks)==2 and picks['CodeChef']==first
            lc=picks['LeetCode']
            a.state=a.json.loads(a.file.read_text())
            assert picks==a.todays_picks(d)
            a.state['profiles']['LeetCode']=dict(handle='user',baseline92=[])
            a.learn_from_activity('LeetCode',a.state['profiles']['LeetCode'],d,[lc['code']])
            assert a.progress(d)['today'][0]['id']==lc['id']
            assert a.todays_picks(d)['CodeChef']==first and a.todays_picks(d)['LeetCode']['url']!=lc['url']
            reject(lambda:a.step('Manual',lc['id'],d))
            a.step('Manual',first['id'],d)
            assert len(a.progress(d)['today'])==2
            assert a.todays_picks(d+a.dt.timedelta(days=1))['LeetCode']['day']!=lc['day']
            print('Both platforms, independent acceptance, restart, duplicate prevention and rollover passed')
            a.vault.mkdir(exist_ok=True)
            assert a.QUOTA941==150000000000
            a.RESERVE=0
            a.QUOTA941=10
            def upload941(name,size,uid):
                return a.chunk_upload(dict(folder='',name=name,size=size,uid=uid*32,offset=0),b'x'*size)
            upload941('a.txt',6,'a')
            obj=a.file_list('')['files'][0]
            (a.vault/'copy').mkdir()
            reject(lambda:a.batch93(dict(action='copy',folder='',to='copy',items=[obj])))
            reject(lambda:a.batch93(dict(action='zip',folder='',name='big.zip',items=[obj])))
            ids=a.trash94(dict(action='trash',items=[obj],folder=''))['ids']
            assert a.file_list('')['used']==6
            reject(lambda:upload941('b.txt',5,'b'))
            upload941('b.txt',4,'b')
            assert a.capacity941()['free']==0
            a.trash94(dict(action='restore',ids=ids))
            assert a.measure941()==10
            a.shareRoot93.mkdir(exist_ok=True)
            (a.shareRoot93/'test.zip').write_bytes(b'123')
            assert a.measure941()==13
            a.QUOTA941=13+a.CHUNK+4
            a.chunk_upload(dict(folder='',name='large.bin',size=a.CHUNK+4,uid='c'*32,offset=0),b'x'*a.CHUNK)
            assert a.measure941()==13+a.CHUNK
            upload941('d.txt',4,'d')
            reject(lambda:a.chunk_upload(dict(folder='',name='large.bin',size=a.CHUNK+4,uid='c'*32,offset=a.CHUNK),b'xxxx'))
            assert a.capacity941()['used']==a.QUOTA941
            print('Files quota, concurrent transfers, shared archives, copy, Trash and restore passed')
        finally:os.chdir(prior)

    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            a.state={'prefs94':{'ai':False}}
            a.chat='12345'
            with patch.object(a,'key94',return_value='fake-key'),patch.object(a.urllib.request,'build_opener') as http,patch.object(a,'send') as sent:
                a.handle_update(message(961,'/groq test'),t)
                assert 'Off' in sent.call_args.args[0] and not http.called
                a.state['prefs94'].update(ai=True,keyHash95=a.hashlib.sha256(b'fake-key').hexdigest())
                a.handle_update(message(962,'/groq test',who=7),t)
                a.handle_update(message(963,'/groq'),t)
                assert not http.called and 'Enabled' in sent.call_args.args[0]
                http.return_value.open.return_value=io.BytesIO(b'{"choices":[{"message":{"content":"server"}}]}')
                a.handle_update(message(964,'/groq test'),t)
                assert 'Groq test passed' in sent.call_args.args[0]
                a.handle_update(message(965,'/groq test'),t)
                assert 'No test request sent' in sent.call_args.args[0] and http.call_count==1
                assert 'Received server' in a.status942(t)
                assert 'fake-key' not in a.file.read_text()
                a.state['groq94']['next']=0
                http.return_value.open.side_effect=TimeoutError()
                assert 'did not pass' in a.probe942(t) and 'timed out' in a.status942(t)
                a.state['groq94'].update(next=0,count=80)
                assert 'No test request' in a.probe942(t) and http.call_count==2
                a.state['groq94']['limits']['20B']['resume']=0
                http.return_value.open.side_effect=None
                http.return_value.open.return_value=io.BytesIO(b'{"choices":[{"message":{"content":"server"}}]}')
                assert 'test passed' in a.probe942(t) and a.state['groq94']['count']==81
                a.state['prefs94']['ai']=False
                with patch.object(a,'history',[dict(CPU=2,time='10:10',ram=[125000,250000],diskBytes=[10**9,2*10**9],uptime=345)]):
                    a.handle_update(message(966,'Could you tell me how much RAM my server is using right now?'),t)
                    assert '128.0 MB / 256.0 MB' in sent.call_args.args[0] and '1.0 GB / 2.0 GB' in sent.call_args.args[0]
            assert '<select' not in Path(__file__).with_name('desk.html').read_text()
            print('Simulated Groq diagnostics, owner isolation, cooldown, daily limit and decimal units passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            a.state=dict(prefs94={'ai':True},contests={},feeds={},events={},done={},status={},sent={},later={},todos={},digest='20:00')
            a.token='TEST';a.QUOTA941=150000000000;a.chat='12345';a.vault=Path('files');a.vault.mkdir()
            t=a.dt.datetime(2026,12,29,10,10)
            a.now=lambda:t
            with patch.object(a,'send') as out,patch.object(a,'telegram') as tg,patch.object(a,'key94',return_value='key'),patch.object(a,'direct95') as api:
                assert a.intent94('hello there',t)=='/unknown' and not api.called
                assert a.prefs94()['ai']==False
                a.state['prefs94']['keyHash95']=a.hashlib.sha256(b'key').hexdigest()
                def reply95():
                    return io.BytesIO(a.json.dumps({'choices':[{'message':{'content':'{"intent":"unknown","reply":"Try one question."}'}}]}).encode())
                api.return_value=reply95()
                assert a.language95('How do I improve my career?',t)[1]=='Try one question.'
                assert b'120b' in api.call_args.args[0].data and a.language95('How should I study?',t)[1]==''
                a.state['groq94']['next']=0
                api.return_value=reply95()
                assert a.language95('Any tips for studying?',t)[1]
                assert b'20b' in api.call_args.args[0].data
                a.state['groq94']['next']=0
                api.side_effect=a.urllib.error.HTTPError('test',429,'limit',{'retry-after':'3600'},None)
                assert a.language95('How about now?',t)[1]=='' and a.state['groq94']['next']>a.time.time()+3500
                api.side_effect=None
                a.state['prefs94']['ai']=False
                n=[4000]
                def say(raw,**kwargs):
                    n[0]+=1;up=message(n[0],raw);up['message'].update(kwargs);out.reset_mock()
                    a.dispatch95(up,t)
                    assert out.called,raw
                    return out.call_args.args[0]
                def press(label):
                    entry=next(b['callback_data'] for row in out.call_args.args[1] for b in row if b['text']==label)
                    n[0]+=1;m=message(n[0],'')['message']
                    a.dispatch95(dict(update_id=n[0],callback_query={'data':entry,'id':'cb','from':m['from'],'message':dict(m,message_id=9)}),t)
                    return out.call_args.args[0]
                assert 'Which classes' in say('half day every Friday')
                assert 'Morning classes' in press('Morning')
                fri=a.dt.date(2027,1,1);thu=fri-a.Delta(days=1)
                assert a.day94(fri)[0]=='am'
                say('half day shifted to Thursday');press('Just that week')
                assert a.day94(thu)[0]=='am' and a.day94(fri)[0]=='college' and a.day94(fri+a.Delta(days=7))[0]=='am'
                say('/undo');assert a.day94(fri)[0]=='am'
                say('I leave at 8:10');press('Every college day')
                assert '08:10' in a.brief95(fri)
                assert '30 minutes' in say('remind me to call home in 30 minutes')
                uid=a.state['follow95']['uid'];assert a.state['events'][uid][:3]==['call home','2026-12-29','10:40']
                assert 'Attached' in say('note use speaker')
                assert list(Path('files/SAM/Reminders').glob('*.txt'))
                say('actually make it 2');press('2 pm')
                assert a.state['events'][uid][2]=='14:00'
                assert 'When' in say('Bro water bottle marchipotha repu gurthu chey')
                press('Before college');uid2=a.state['follow95']['uid']
                assert a.state['events'][uid2][:3]==['water bottle','2026-12-30','08:05']
                say('remind me to submit assignment');press('In 30 min');press('Add details')
                tg.return_value={'file_path':'documents/a.pdf','file_size':5}
                api.return_value=io.BytesIO(b'hello')
                assert 'Attached' in say('',document={'file_id':'a','file_name':'Lab.pdf'})
                assert Path('files/SAM/Documents/Lab.pdf').read_bytes()==b'hello'
                say('/files Lab');assert 'Lab.pdf' in press('SAM/Documents/Lab.pdf')
                say('remind me every Friday at 6 pm to check labs')
                u=a.state['follow95']['uid']
                assert a.state['events'][u]==['check labs','2027-01-01','18:00',7]
                say('remind me to walk daily at 7 pm except weekends')
                u=a.state['follow95']['uid']
                assert not any(x[1]==u for x in a.agenda(a.dt.date(2027,1,2)))
                say('remind me to drink water in 10 minutes');press('Cancel reminder');press('Cancel reminder')
                assert not any(x[0]=='drink water' for x in a.state['events'].values())
                key=uid+'_'+str(t.date());code=a.buttons(key)[0][0]['callback_data'].split(':')[1]
                a.state['reply94']={'84':code}
                assert '10:15' in say('five more minutes',reply_to_message={'message_id':84})
                assert a.state['later'][key].endswith('10:15:00')
                say('/career');assert 'previous-year' in press('Both papers')
                press('Schedule 30 min')
                assert any('previous-year question' in x[0] for x in a.state['events'].values())
                assert '15' in say('remind me to submit Lab 8 at 3 pm')
                u=a.state['follow95']['uid']
                assert a.state['events'][u][0]=='submit Lab 8'
                assert 'mark' in say('remind me to email prof after I finish lab 8')
                a.state['done'][u+'_'+str(t.date())]=True
                a.state['in95']=str(t.date())
                a.sam_tick95(t)
                assert 'email prof' in out.call_args.args[0]
                a.sam_tick95(t)
                assert not a.state['dependent95']
                assert '07:55' in say('remind me to pack laptop 15 minutes before college')
                assert 'No generated reply' in say('/groq reply')
                a.state['prefs94']['ai']=True
                a.state['groq94']['next']=0
                a.state['groq94']['limits']['20B']['resume']=0
                api.return_value=reply95()
                assert 'Groq replied' in say('/groq reply')
                body=a.json.loads(api.call_args.args[0].data)
                assert body['response_format']['json_schema']['strict'] and b'speaker' not in api.call_args.args[0].data
                a.state['prefs94']['ai']=False
                print('SAM local reminders, attachments, calendar exceptions, career and simulated Groq responses passed')
                tg.return_value={'username':'test_bot'}
                say('/invite');press('15 min');code=next(iter(a.demo95))
                def guest(txt):
                    n[0]+=1;g=message(n[0],txt,who=333);g['message']['chat']['id']=333
                    a.dispatch95(g,t)
                guest('/start '+code);press('Approve')
                assert a.demo95[code]['approved']
                guest('/todo Secret task');assert tg.call_args.kwargs['text']==a.sample95 and 'Secret task' not in str(a.state['events'])
                say('/guests');press('Revoke 333');assert not a.demo95
                tg.reset_mock();guest('/server');assert not tg.called
                out.reset_mock()
                for h,m in [(23,20),(23,20),(23,30),(23,31)]:a.sam_tick95(t.replace(hour=h,minute=m))
                assert out.call_count==2,out.call_args_list
                t=t.replace(day=30,hour=7,minute=0)
                a.sam_tick95(t);a.sam_tick95(t)
                assert 'punching in' in out.call_args.args[0] and out.call_count==3
                press('5 more minutes')
                a.sam_tick95(t+a.Delta(minutes=3));a.sam_tick95(t+a.Delta(minutes=5))
                assert 'Five minutes' in out.call_args.args[0]
                print('Guest approval, fictional data isolation, revocation and quiet-hour transitions passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            a.state=dict(prefs94={'ai':True,'keyHash95':a.hashlib.sha256(b'key').hexdigest()},events={},done={},later={},sent={},todos={},contests={},status={},feeds={},profiles={},buttons={},digest='20:00')
            t=a.dt.datetime(2026,12,29,10,10)
            a.now=lambda:t;a.chat='12345';a.vault=Path('files');a.vault.mkdir()
            a.recent951.clear()
            with patch.object(a,'send') as out,patch.object(a,'telegram') as tg,patch.object(a,'key94',return_value='key'),patch.object(a,'direct95') as api:
                assert 'remind you' in say('Lab report due Friday at 4 pm')
                assert 'lab report' in say('/deadlines').lower()
                assert 'Reversed' in say('/undo')
                assert 'Mon, Fri' in say('Remind me to revise every Monday and Friday at 6 pm through 2027-01-31 except 2027-01-08'),out.call_args
                u=next(iter(a.state['events']))
                assert a.state['events'][u][1:]==['2027-01-01','18:00',1]
                assert all(bool(a.raw94(a.dt.date.fromisoformat(d)))==want for d,want in [('2027-01-01',True),('2027-01-02',False),('2027-01-04',True),('2027-01-08',False),('2027-02-01',False)])
                assert 'Reversed' in say('/undo') and not a.state['events']
                say('Remind me to revise every Monday and Friday at 6 pm through 2027-01-31 except 2027-01-08')
                press('Change time')
                assert 'Mon, Fri' in say('7 pm')
                assert next(iter(a.state['events'].values()))[2]=='19:00'
                assert not a.raw94(a.dt.date(2027,1,8))
                assert 'Reversed' in say('/undo') and next(iter(a.state['events'].values()))[2]=='18:00'
                a.state['events'].clear();a.state['details95'].clear()
                assert 'college days' in say('Remind me to pack lunch every college day at 8 am')
                assert 'Choose' in say('/reminders')
                assert 'Reversed' in say('/undo')
                assert 'silent' in say('Bro class lo unna')
                press('1 hour')
                assert a.state['focus94'].startswith('2026-12-29T11:10')
                say('in class')
                assert out.call_args.args[1][0][0]['text']=='1 hour'
                assert 'Reversed' in say('undo') and not a.state.get('focus94')
                say('remind me to submit lab in 30 minutes')
                assert 'Repeat' in say('what about tomorrow?')
                press('Yes')
                assert len(a.state['events'])==2
                say('/undo')
                assert len(a.state['events'])==1
                assert not api.called
                with patch.object(a,'notify') as notify:
                    a.deliver951('id','title','ref');a.deliver951('id','title','ref')
                    assert notify.call_count==1
                api.return_value=reply95()
                api.return_value.headers={'X-RateLimit-Remaining-Requests':'16','X-RateLimit-Limit-Requests':'100','X-RateLimit-Reset-Requests':'12m15s','X-RateLimit-Remaining-Tokens':'4010','X-RateLimit-Limit-Tokens':'8000','X-RateLimit-Reset-Tokens':'3.1s'}
                assert a.language95('Tell me about arrays',t)[1]
                assert '16/100 requests' in a.status942(t) and a.seconds951('12m15s',0)==735
                a.state['groq94']['next']=0;api.return_value=reply95()
                assert a.language95('Inka easy ga cheppu',t)[1]
                req=a.json.loads(api.call_args.args[0].data)
                assert 'qwen' in req['model'] and req['messages'][1]['content']=='Tell me about arrays'
                a.state['groq94']['next']=0;api.return_value=reply95()
                assert a.language95('Tell me more please',t+a.Delta(minutes=16))[1]
                assert len(a.json.loads(api.call_args.args[0].data)['messages'])==2
                say('/forget');assert not a.recent951
                pic=a.store95('SAM/Photos','pic.png',b'\x89PNG\r\n\x1a\n')
                api.reset_mock()
                uid=next(iter(a.state['events']))
                a.attach95(t,uid,pic,'Exam details')
                old=a.state['todos'][uid]['note']
                a.adjustAttachments951(uid,old,'new note')
                assert 'file' not in a.state['details95'][uid] and 'note' not in a.state['details95'][uid]
                assert a.item93(a.library_folder(pic['folder']),pic).exists()
                out(*a.filecard95(t,pic));press('Read text')
                assert not api.called
                press('Keep private');assert not api.called
                out(*a.filecard95(t,pic));press('Explain image')
                a.state['groq94']['next']=0
                api.return_value=io.BytesIO(b'{"choices":[{"message":{"content":"{\\"summary\\":\\"Lab due\\",\\"title\\":\\"Submit lab\\"}"}}]}')
                assert 'Lab due' in press('Send this image'),out.call_args
                assert api.call_count==1 and b'data:image/png;base64' in api.call_args.args[0].data
                assert len(a.state['events'])==1
                press('Dismiss');assert len(a.state['events'])==1
                print('SAM recurrence, exceptions, undo, buttons, deduplication, simulated quotas, chat context and image approval passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            t=a.dt.datetime(2026,12,29,12,27)
            a.now=lambda:t;a.chat='12345';a.token='TEST'
            a.state=dict(events={},todos={},sent={},later={},done={},status={},contests={},feeds={},buttons={},profiles={},prefs94={'ai':True,'keyHash95':a.hashlib.sha256(b'key').hexdigest()})
            a.vault=Path('files');a.vault.mkdir()
            with patch.object(a,'send') as out,patch.object(a,'telegram') as tg,patch.object(a,'key94',return_value='key'),patch.object(a,'direct95') as api:
                exact='friday reminder cancel cheyi bro just date change chesaru inka fix cheyiledhu'
                def make(s):
                    old=set(a.state['events']);say(s)
                    return (set(a.state['events'])-old).pop()
                w=make('Remind me to pack water bottle tomorrow at 8:05 am')
                water=list(a.state['events'][w])
                u=make('Lab report due Friday at 4 pm')
                original=list(a.state['events'][u])
                assert original==['lab report','2027-01-01','16:00',0]
                assert 'water bottle' in say('/deadlines')
                assert 'lab report' in say(exact)
                assert a.state['events']=={w:water,u:original}
                press('Keep as is')
                assert len(a.state['events'])==2
                f=a.store95('SAM/Attachments','lab.pdf',b'study')
                a.attach95(t,u,f,'Submit PDF')
                meta=a.state['todos'][u].copy()
                a.state['later'][u+'_2027-01-01']='2027-01-01T16:30:00'
                a.state['dependent95']={'d':dict(title='test',name='report',key=u+'_2027-01-01')}
                say('/deadlines')
                assert 'aapamantara' in say(exact)
                assert 'aapesanu' in press('Cancel it for now')
                assert not a.state['later'] and not a.state['dependent95']
                assert a.state['events']=={w:water}
                a.state=a.json.loads(a.file.read_text())
                assert not a.raw94(a.dt.date(2027,1,1))
                assert 'Awaiting a date' in say('/deadlines')
                assert 'Waiting' in say('/paused')
                press(out.call_args.args[1][0][0]['text'])
                assert 'What time' in say('Monday')
                assert '04 Jan 2027 at 16:00' in say('4 pm')
                assert 'Scheduled' in press('Schedule')
                assert a.state['events'][u]==['lab report','2027-01-04','16:00',0]
                assert a.state['dependent95']['d']['key']==u+'_2027-01-04'
                assert a.state['todos'][u]==meta and a.state['details95'][u]['file']==f
                assert 'Reversed' in say('/undo') and u in a.state['paused952']
                assert 'Schedule lab report' in say('Lab report new date Friday at 4 pm')
                press('Schedule')
                assert a.state['events'][u]==original
                second=make('Remind me to buy milk Friday at 7 pm')
                assert 'Which reminder' in say(exact)
                press(next(row[0]['text'] for row in out.call_args.args[1] if 'lab report' in row[0]['text']))
                a.state['events'][u][2]='16:30'
                assert 'changed' in press('Cancel it for now') and u in a.state['events']
                assert 'unchanged' in say("Don't cancel Friday reminders")
                say('cancel lab report reminder')
                assert 'Cancelled' in press('Cancel reminder')
                assert u not in a.state['events'] and a.state['events'][w]==water and second in a.state['events']
                assert 'Reversed' in say('/undo') and a.state['todos'][u]==meta
                assert not api.called
                out.reset_mock();a.dispatch95(message(99202,exact,who=99),t)
                assert not out.called and u in a.state['events']
                for _ in range(3):
                    picks=a.todays_picks(t.date())
                    a.step('Accepted',picks['CodeChef']['id'],t.date())
                a.deliver_next();a.deliver_next()
                assert out.call_count==1 and 'CodeChef 3 · LeetCode 0' in out.call_args.args[0]
                assert out.call_args.args[1][0][0]['url'].startswith('https://leetcode.com/')
                assert len(a.progress(t.date())['today'])==3
                print('Friday reminder, Telugu-English matching, confirmation, pause, restart, reschedule, conflicts, undo and mixed-platform recap passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            t=a.dt.datetime(2026,12,29,12,27)
            a.now=lambda:t;a.chat='12345';a.token='TEST'
            a.state=dict(events={},todos={},sent={},later={},done={},status={},contests={},feeds={},buttons={},profiles={},prefs94={'ai':True,'keyHash95':a.hashlib.sha256(b'key').hexdigest()})
            a.vault=Path('files');a.vault.mkdir()
            import io
            with patch.object(a,'send') as out,patch.object(a,'telegram') as tg,patch.object(a,'key94',return_value='key'),patch.object(a,'direct95') as api:
                def offer(*ops):
                    a.state['groq94']={}
                    api.return_value=io.BytesIO(a.json.dumps({'choices':[{'message':{'content':a.json.dumps(dict(actions=ops))}}]}).encode())
                def req():return a.json.loads(api.call_args.args[0].data)
                assert not a.enabled96()
                say('/sam');press('Enable on Free')
                assert a.enabled96() and not api.called
                offer(dict(op='remind',title='Lab report',date='2027-01-01',time='16:00'))
                say('add Lab report due Friday at 4 pm')
                assert req()['response_format']['json_schema']['strict'] is True and 'tools' not in req() and req()['model']==a.models951['20B']
                u=next(iter(a.state['events']))
                assert a.state['events'][u]==['Lab report','2027-01-01','16:00',0]
                offer(dict(op='pause',date='2027-01-01'))
                assert 'Lab report' in say(exact) and u in a.state['events']
                assert req()['model']==a.models951['Qwen'] and 'Lab report' in req()['messages'][1]['content']
                assert 'Paused' in press('Cancel it for now') and u in a.state['paused952']
                a.state=a.json.loads(a.file.read_text())
                offer(dict(op='restore',title='it',date='2027-01-04',time='16:00'))
                assert '04 Jan' in say('Monday anta bro same time')
                assert 'Scheduled' in press('Confirm')
                assert a.state['events'][u][1]=='2027-01-04'
                say('Cancel it for now');press('Keep as is')
                assert u in a.state['events']
                offer(dict(op='move',title='it',date='2027-01-05',time='14:00'))
                say('Tuesday instead, two in the afternoon')
                a.state['events'][u][2]='15:15'
                assert 'Nothing changed' in press('Confirm') and a.state['events'][u][2]=='15:15'
                offer(dict(op='cancel',title='Lab report',shell='anything'))
                assert 'rephrase' in say('Lab report?') and u in a.state['events']
                offer(dict(op='remind',title='sleep',minutes=720))
                assert 'quiet hours' in say('Remind me to sleep in twelve hours')
                print('Simulated Groq structured actions, consent, contextual pause, restart, restore, quiet hours and stale target guards passed')
                college=dict(op='college',mode='am',date='2027-01-01',repeat='weekly')
                away=dict(op='away',date='2027-01-01',time='15:00',end='17:00')
                milk=dict(op='remind',title='Buy milk',minutes=30)
                offer(college,away,milk)
                say('Morning classes every Friday, movie this Friday from 3 to 5 pm and milk in half an hour')
                assert len(a.state['events'])==1
                ans=press('Confirm all')
                assert '/undo' in ans,ans
                assert len(a.state['events'])==2 and a.day94(a.dt.date(2027,1,8))[0]=='am'
                assert 'Buy milk' in say('/history')
                assert 'Reversed' in say('/undo') and len(a.state['events'])==1
                assert a.day94(a.dt.date(2027,1,8))[0]!='am'
                offer(milk,milk)
                say('Buy milk twice')
                assert 'Nothing changed' in press('Confirm all') and len(a.state['events'])==1
                offer(dict(op='remember',title='Use professional English'))
                say('Remember to keep things professional')
                press('Remember')
                assert 'professional' in say('/memory') and 'Week of' in say('/week')
                print('Confirmed batch, weekly schedule, history, preference, undo and duplicate rollback passed')
                a.store95('SAM/Attachments','Lab A.pdf',b'a')
                a.store95('SAM/Attachments','Lab B.pdf',b'b')
                offer(dict(op='files',title='Lab'))
                a.state['groq94']={'limits':{'20B':{'resume':a.time.time()+60}}}
                ans=say('Find my lab PDFs')
                assert 'Choose a file' in ans,ans
                assert req()['model']==a.models951['Qwen']
                second=a.state['files96']['rows'][1]['name']
                offer(dict(op='share_file',index=2))
                assert second in say('Get me a link to the second one')
                assert second not in req()['messages'][1]['content']
                assert 'No link' in press('Cancel')
                api.reset_mock()
                say('note private journal password')
                assert not api.called
                offer(dict(op='week'))
                api.side_effect=[a.urllib.error.HTTPError('https://api.groq.com',404,'unavailable',{},None),api.return_value]
                assert 'Week of' in say('What does my week look like?')
                assert api.call_count==2 and req()['model']==a.models951['Qwen']
                api.reset_mock();a.state['groq94']={}
                api.side_effect=a.urllib.error.HTTPError('https://api.groq.com',429,'rate limited',{'retry-after':'120'},None)
                raw='Plan milk and tea in thirty minutes'
                assert 'Saved locally' in say(raw)
                assert api.call_count==1 and a.state['groq94']['next']>=a.time.time()+118
                say('/pending');press('Retry · '+raw[:36])
                assert api.call_count==1 and len(a.state['pending96'])==1
                api.side_effect=None;offer(milk)
                say('/pending');press('Retry · '+raw[:36])
                assert len(a.state['events'])==1
                press('Confirm')
                assert not a.state['pending96'] and len(a.state['events'])==2
                print('File selection, privacy, link review, model fallback, simulated 429 cooldown and opt-in retry passed')
                a.state['tg96']={};tg.return_value=True;tg.reset_mock()
                for i in range(100,205):a.track96({'message_id':i},'bot')
                a.track96({'message_id':210},'user')
                a.track96({'message_id':88,'date':int(a.time.time()-172801)},'bot')
                say('/clear');press('Keep chat')
                assert len(a.state['tg96'])==106
                say('/clear');press('SAM’s replies')
                batches=[k.kwargs['message_ids'] for k in tg.call_args_list if k.args[0]=='deleteMessages']
                assert list(map(len,batches))==[100,5] and set(sum(batches,[]))==set(range(100,205))
                assert list(a.state['tg96'])==['210']
                say('/clear')
                a.track96({'message_id':250},'user')
                press('Both sides')
                assert list(a.state['tg96'])==['250'] and len(a.state['events'])==2
                out.reset_mock();a.dispatch95(message(93004,'/clear',room='group'),t)
                assert not out.called
                key=a.keys95(t,[[('Temporary','temp')]],life=5)
                a.track96({'message_id':255},'bot',key)
                a.cleanKeys96(t+a.Delta(seconds=7))
                assert '255' not in a.state['keyboard96']
                say('/forget')
                assert not any(a.state.get(k) for k in ('turns96','corrections96','log96','recentUndo951','files96','pending96'))
                print('Simulated Telegram cleanup, batch limits, sender and age filters, protected new messages, expired controls and memory reset passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            t=a.dt.datetime(2026,12,29,13,14)
            a.now=lambda:t;a.chat='12345';a.token='TEST'
            a.state=dict(events={},todos={},sent={},later={},done={},status={},contests={},feeds={},buttons={},profiles={},prefs94={'ai':True,'keyHash95':a.hashlib.sha256(b'key').hexdigest()})
            a.vault=Path('files');a.vault.mkdir()
            with patch.object(a,'send') as out,patch.object(a,'telegram') as tg,patch.object(a,'key94',return_value='key'),patch.object(a,'direct95') as api:
                say('/sam');press('Enable on Free')
                def full(**fields):
                    obj={k:0 if v['type']=='integer' else '' for k,v in a.schema961()['properties']['actions']['items']['properties'].items()}
                    obj.update(fields);return obj
                offer(full(op='remind',title='Lab report',date='2026-12-29',time='16:00',repeat='weekly'))
                ans=say('add Lab report due Friday at 4 pm')
                assert '01 Jan 2027' in ans and 'weekly' not in ans and not a.state['events'],ans
                press('Confirm')
                assert list(a.state['events'].values())==[['Lab report','2027-01-01','16:00',0]]
                assert 'Planner change saved' in say('/debug')
                offer(full(op='remind',title='Take assignment printouts'))
                ans=say('Bro repu clg ki velle mundhu 8 ki assignment printouts teesukellali marchipokunda chudu')
                assert '30 Dec 2026, 08:00' in ans,ans
                press('Confirm')
                assert len(a.state['events'])==2
                offer(full(op='remind',title='Kubernetes record',date='2026-12-30',time='17:00'))
                say('Remind me to submit my Kubernetes record tomorrow at 5 pm.')
                uid=a.state['follow95']['uid']
                dbg=say('/debug')
                assert 'Groq → SAM' in dbg and '20B strict' in dbg and 'Planner change saved' in dbg and 'Kubernetes' not in dbg,dbg
                a.state=a.json.loads(a.file.read_text())
                offer(full(op='remind',title='Kubernetes record',date='2026-12-30',time='17:00'))
                ans=say('Actually madam changed it to Friday at the same time.')
                assert '01 Jan 2027, 17:00' in ans and 'Move' in ans,ans
                assert a.state['events'][uid][1]=='2026-12-30'
                press('Confirm')
                assert len(a.state['events'])==3 and a.state['events'][uid][1:]==['2027-01-01','17:00',0]
                assert 'move 2027-01-01 17:00' in say('/debug')
                assert 'Reversed' in say('/undo')
                print('IST year boundary, weekly misinterpretation, printouts, contextual correction after restart and action trace passed')
                offer(full(op='college',mode='am',date='2026-12-30'),full(op='away',date='2026-12-30',time='14:00',end='18:00'))
                ans=say('Repu morning classes matrame unnayi, afternoon 2 nunchi 6 varaku friends tho movie ki velthunna. Adjust my schedule accordingly.')
                assert 'Morning classes' in ans and '14:00–18:00' in ans,ans
                press('Confirm all')
                assert a.state['prefs94']['days']['2026-12-30']['away']==[['14:00','18:00']]
                a.store95('SAM/Documents','photo.txt',b'n')
                a.store95('SAM/Documents','IMG_1234.JPG',b'i')
                offer(full(op='files',title='photo',media='photo',date='2026-12-29'))
                assert 'IMG_1234.JPG' in say('Can you find the Photo I saved recently?')
                offer(full(op='server'))
                api.reset_mock()
                api.side_effect=[a.urllib.error.HTTPError('https://api.groq.com',400,'bad',{},io.BytesIO(b'{"error":{"failed_generation":"sensitive"}}')),api.return_value]
                ans=say('Is my server doing okay or should I be worried about its memory consumption?')
                assert api.call_count==2 and req()['response_format']=={'type':'json_object'},ans
                dbg=say('/debug')
                assert 'HTTP 400' in dbg and 'Qwen JSON' in dbg and 'server' in dbg and 'sensitive' not in dbg,dbg
                api.side_effect=None
                offer(full(op='speak',text='Try a short review and take the evening off.'))
                assert 'short review' in say('Honestly, I’m exhausted today. What would you suggest?')
                calls=api.call_count
                say('/week')
                assert 'Route · Local' in say('/debug') and api.call_count==calls
                say('/forget')
                assert 'no trace' in say('/debug')
                print('Structured schedule, photo filtering, simulated HTTP 400 recovery, privacy and local traces passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            t=a.dt.datetime(2026,12,29,13,26,14)
            a.now=lambda:t;a.chat='12345';a.token='TEST'
            a.state=dict(events={},todos={},sent={},later={},done={},status={},contests={},feeds={},buttons={},profiles={},prefs94={'ai':True,'keyHash95':a.hashlib.sha256(b'key').hexdigest()})
            a.vault=Path('files');a.vault.mkdir()
            with patch.object(a,'send') as out,patch.object(a,'telegram') as tg,patch.object(a,'key94',return_value='key'),patch.object(a,'direct95') as api:
                say('/sam');press('Enable on Free')
                original=a.snapshot951()
                for i in range(9):a.pending96(t,'example '+str(i))
                originals=a.copy.deepcopy(a.state['pending96'])
                task=full(op='remind',title='Return library books',date='2026-12-30',time='10:00')
                offer(task)
                nowsec=int(a.time.time())
                a.state['groq94']=dict(day=str(t.date()),count=15,result942='HTTP 400',model95='20B',next=nowsec+1283,limits={'20B':dict(at=nowsec-517,resume=nowsec+1283,remainingrequests=91),'Qwen':dict(remainingrequests=97)})
                assert 'Eligible for planning · 120B, Qwen' in say('/groq'),out.call_args.args[0]
                question='Bro repu clg ki vellinappudu library books return cheyali, 10 ki gurthu chey.'
                ans=say('/try '+question)
                assert '10:00' in ans and 'No changes' in ans and req()['model']==a.models951['Qwen'],ans
                assert 'test only' in say('/debug') and not a.state.get('turns96')
                assert a.state['pending96']==originals and a.snapshot951()==original
                assert a.state['groq94']['count']==16 and a.state['groq94']['limits']['20B']['resume']==nowsec+1283
                api.reset_mock()
                for err in ('Rate limited','HTTP 400 · invalid_request_error','Key rejected'):
                    a.state['groq94']=dict(result942=err,model95='20B',next=nowsec+1283,limits={'20B':dict(at=nowsec-517,resume=nowsec+1283)})
                    assert 'No usable' in say('/try '+question) and not api.called
                raw='Repu morning 8 ki ID card teesukovali, afternoon 1 ki bank ki call cheyali, night 9 ki assignment submit cheyali. Anni gurthu chey.'
                assert 'private' in say(raw)
                assert 'privacy' in say('/debug')
                assert 'Kept local' in say('/try '+raw) and not api.called
                assert a.state['pending96']==originals
                assert 'Saved locally' in say('Repu afternoon classes cancel ayyayi, morning matrame clg untadhi.')
                assert 'still in' in say('Ee Friday nunchi every Friday morning classes matrame untayi, remember that.')
                assert a.state['pending96'][:9]==originals and len(a.state['pending96'])==10
                assert not api.called and a.snapshot951()==original
                print('Legacy HTTP 400 isolation, independent quota safety, read-only /try, privacy and full queue protection passed')
                offer(full(op='local'))
                assert 'Nothing changed' in say('Repu afternoon classes cancel ayyayi, morning matrame clg untadhi.')
                assert a.snapshot951()==original
                offer(task)
                assert 'several times' in say(raw.replace('bank','library'))
                assert a.snapshot951()==original
                offer(task);say(question)
                assert a.snapshot951()==original
                press('Confirm')
                assert list(a.state['events'].values())==[['Return library books','2026-12-30','10:00',0]]
                offer(full(op='remind',title='Return my library books',date='2026-12-30',time='10:00'))
                assert 'already scheduled' in say('Remind me to return my library books tomorrow at 10 am.')
                assert len(a.state['events'])==1
                assert 'Return library books' in say('/deadlines')
                print('Conservative handoff, collapsed multi-reminder protection, ambiguous timing review, duplicate check and local read passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            t=a.dt.datetime(2026,12,29,13,38,12)
            a.now=lambda:t;a.chat='12345';a.token='TEST'
            a.state=dict(events={},todos={},sent={},later={},done={},status={},contests={},feeds={},buttons={},profiles={},prefs94={'ai':True,'keyHash95':a.hashlib.sha256(b'key').hexdigest()})
            a.vault=Path('files');a.vault.mkdir()
            with patch.object(a,'send') as out,patch.object(a,'telegram') as tg,patch.object(a,'key94',return_value='key'),patch.object(a,'direct95') as api:
                say('/sam');press('Enable on Free')
                def paced(text,seconds):
                    pulses=a.threading.Event()
                    def typing(method,**kwargs):
                        if method=='sendChatAction' and kwargs==dict(chat_id='12345',action='typing'):pulses.set()
                        return True
                    tg.side_effect=typing
                    class Timer:
                        def __init__(self):self.d=0;self.sleeps=[]
                        def time(self):return time.time()
                        def monotonic(self):return self.d
                        def sleep(self,d):self.sleeps.append(d);self.d+=d
                    timer=Timer()
                    def provider(*args):
                        assert pulses.wait(2)
                        timer.d+=seconds
                        return api.return_value
                    api.side_effect=provider
                    with patch.object(a,'time',timer):
                        result=say(text,message_id=n[0]+1)
                    api.side_effect=None;tg.side_effect=None
                    assert pulses.is_set()
                    return result,timer
                import time
                offer(full(op='remind',title='Drink water',minutes=5,repeat='once',text='Water'))
                ans,timer=paced('Bro oka 5 mins tarvatha water thagamani gurthu chey.',.25)
                assert req()['reasoning_effort']=='low' and req()['model']==a.models951['Qwen']
                assert timer.sleeps==[.95] and '13:43' in ans,ans
                assert 'Planning · 1.2 s' in say('/debug')
                tomorrow='2026-12-30'
                offer(*[full(op='remind',title=x,date=tomorrow,time=at) for x,at in [('Project discussion','9 AM'),('Library','14:00:00'),('Gym','7 pm')]])
                ans,timer=paced('Repu morning 9 ki project discussion, afternoon 2 ki library ki vellali, evening 7 ki gym. Gurthu chey.',.5)
                assert timer.sleeps==[1.3] and all(at in ans for at in ('09:00','14:00','19:00')),ans
                tg.reset_mock();press('Keep as is')
                offer(full(op='remind',title='Dinner',date='2027-01-01',time='18:00'))
                ans,timer=paced('Friday evening 6 ki friends tho dinner undhi.',3)
                assert timer.sleeps==[] and '18:00' in ans
                press('Confirm')
                tg.reset_mock();say('/debug',message_id=5501);say('/deadlines',message_id=5502)
                assert not tg.called
                print('Typing indicator, Qwen planning effort, short and batch pacing, no extra slow-response delay and command bypass passed')
                before=a.snapshot951()
                offer(full(op='remind',title='Walk',minutes=15))
                bad=io.BytesIO(a.json.dumps({'choices':[{'message':{'content':a.json.dumps(dict(actions=[full(op='remind',title='Walk',minutes=15,date='2026-12-29')]))}}]}).encode())
                api.reset_mock();api.side_effect=[bad,api.return_value]
                ans=say('Remind me in fifteen minutes to walk')
                assert api.call_count==2 and before==a.snapshot951() and '13:53' in ans,ans
                dbg=a.debug961()
                assert 'strict retry' in dbg and 'mixed relative' in dbg and 'Awaiting confirmation' in dbg,dbg
                press('Confirm')
                assert len(a.state['events'])==3
                api.reset_mock();api.side_effect=None
                offer(full(op='cancel',title='Dinner',extra='untrusted'))
                say('cancel dinner')
                assert api.call_count==1 and 'unknown field' in say('/debug') and len(a.state['events'])==3
                print('Validation retry bound, repaired action confirmation and unknown field rejection passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            t=a.dt.datetime(2026,12,29,13,47)
            a.now=lambda:t;a.chat='12345';a.token='TEST'
            a.state=dict(events={},todos={},sent={},later={},done={},status={},contests={},feeds={},buttons={},profiles={},prefs94={'ai':True,'keyHash95':a.hashlib.sha256(b'key').hexdigest()})
            a.vault=Path('files');a.vault.mkdir()
            with patch.object(a,'send') as out,patch.object(a,'telegram') as tg,patch.object(a,'key94',return_value='key'),patch.object(a,'direct95') as api,patch.object(a.time,'sleep'):
                say('/sam');press('Enable on Free')
                fri='2027-01-01';sat='2027-01-02';wed='2026-12-30'
                offer(full(op='remind',title='friends dinner',date=fri,time='18:00'))
                ans=say('Friday evening 6 ki friends tho dinner undhi. Remind me.',message_id=7714)
                assert '18:00' in ans and not a.state['events']
                assert '18:00' in press('Confirm')
                u=a.state['follow95']['uid']
                assert a.state['linked964']['7714']['uid']==u
                a.track96(dict(message_id=7716),'bot',out.call_args.args[1])
                a.state=a.json.loads(a.file.read_text())
                def shift(**kwargs):
                    return say('Actually Saturday ki shift ayyindhi, time same eh.',**kwargs)
                offer(full(op='restore',title='Dinner with friends',date=sat,time='10:00'))
                ans=shift()
                assert 'Move friends dinner' in ans and 'Sat 02 Jan 2027, 18:00' in ans and a.state['events'][u][1]==fri,ans
                press('Keep as is')
                offer(full(op='move',title='Dinner with friends',date=sat))
                ans=say('Please move dinner with friends to Saturday')
                assert 'Move friends dinner' in ans and '18:00' in ans,ans
                press('Keep as is')
                offer(full(op='remind',title='Study',date=wed,time='14:00'))
                say('Study tomorrow at 2 pm',message_id=7719)
                other=a.state['follow95']['uid']
                assert other!=u
                assert a.state['linked964']['7719']['uid']==other
                for mid in (7714,7716):
                    offer(full(op='move',date=sat,title='it'))
                    ans=shift(reply_to_message=dict(message_id=mid,text='DO_NOT_SEND_ME'),message_id=mid+10)
                    assert 'Move friends dinner' in ans and '18:00' in ans and 'Study' not in ans,ans
                    data=req()['messages'][1]['content']
                    assert 'DO_NOT_SEND_ME' not in data and a.json.loads(data)['context']['quoted_task']
                    assert 'Matched the quoted' in a.debug961() and a.state['events'][u][1]==fri
                    if mid==7714:press('Keep as is')
                    else:press('Confirm')
                assert a.state['events'][u][1:]==[sat,'18:00',0] and a.state['events'][other][1]==wed
                assert 'Reversed' in say('/undo') and a.state['events'][u][1]==fri
                print('Dinner correction, preserved time, identity after restart, original and bot quotes, quote privacy and undo passed')
                before=a.snapshot951()
                offer(full(op='move',title='unrelated',date=sat))
                assert 'Which reminder' in shift()
                key=next(b['text'] for row in out.call_args.args[1] for b in row if b['text'].startswith('Study'))
                ans=press(key)
                assert 'Move Study' in ans and a.snapshot951()==before,ans
                press('Keep as is')
                api.reset_mock()
                assert 'can’t link' in shift(reply_to_message=dict(message_id=8444)) and not api.called
                a.state['done'][u+'_'+fri]=True
                assert 'can’t link' in shift(reply_to_message=dict(message_id=7714)) and not api.called
                a.state['done'].clear()
                assert a.snapshot951()==before
                print('Unmatched edit selection, closed and unknown quoted requests fail safely')
                raw='Repu afternoon classes cancel ayyayi, morning matrame clg untadhi. Evening friends tho movie 4 to 7.'
                college=full(op='college',mode='am',date=wed)
                away=full(op='away',date=wed,time='16:00',end='19:00')
                offer(full(op='cancel',title='friends dinner'))
                wrong=api.return_value
                offer(college,away)
                api.reset_mock();api.side_effect=[wrong,api.return_value]
                ans=say(raw)
                assert 'Morning classes' in ans and '16:00–19:00' in ans and api.call_count==2 and before==a.snapshot951(),ans
                press('Confirm all')
                day=a.state['prefs94']['days'][wed]
                assert day['mode']=='am' and day['away']==[['16:00','19:00']] and a.state['events'][u][1]==fri,day
                say('/undo')
                assert before==a.snapshot951()
                offer(college)
                bad=api.return_value
                offer(full(op='college',mode='pm',date=wed),away)
                api.reset_mock();api.side_effect=[bad,api.return_value]
                ans=say(raw)
                assert before==a.snapshot951() and api.call_count==2 and 'Confirm all' not in ans and 'Nothing changed' in ans,ans
                api.side_effect=None
                say('/forget')
                assert not a.state.get('linked964')
                print('Class cancellation, outing repair, incomplete and inverted schedule rejection, batch undo and privacy reset passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();shutil.copy('index.html',scratch);os.chdir(scratch)
        try:
            t=a.dt.datetime(2026,12,29,16,6)
            a.now=lambda:t;a.chat='12345';a.token='TEST'
            d=t.date();day=str(d)
            a.state=dict(events={'0':['CodeChef practice','2026-01-01','07:00,13:00,20:00',1],'1':['LeetCode daily','2026-01-01','08:00',1],'2':['CodeChef practice notes',day,'21:30',0]},todos={'2':{}},sent={},later={},done={},status={},contests={},feeds={},buttons={},profiles={},prefs94={'ai':True,'keyHash95':a.hashlib.sha256(b'key').hexdigest()},digest='20:00')
            a.vault=Path('files');a.vault.mkdir()
            def solve965(site,method='Accepted'):
                p=a.training(d)
                v=a.todays_picks(d)[site]
                a.step(method,v['id'],d)
                return v['id']
            cc='0_'+day;lc='1_'+day
            solve965('CodeChef');solve965('CodeChef')
            assert a.snapshot()['credit965']=={}
            last=solve965('CodeChef','Manual')
            # Simulate a planner from before the per-platform roll-up existed.
            a.state.pop('platform965')
            a.save();a.state=a.json.loads(a.file.read_text())
            assert a.snapshot()['credit965']=={cc:3,lc:-1}
            assert [x['uid'] for x in a.schedule931(d)]==['2']
            assert {x['uid']:x['finished'] for x in a.schedule931(d,False)}=={'0':True,'2':False}
            assert not a.state['done']
            assert cc in a.page(d,False)
            a.step('undo',last,d)
            assert a.snapshot()['credit965']=={}
            solve965('LeetCode')
            assert a.snapshot()['credit965']=={cc:2,lc:1}
            assert not a.state['done']
            t+=a.Delta(days=1)
            snap=a.snapshot()
            assert snap['credit965']=={cc:2,lc:1} and snap['practiceCount']==0
            assert all(not x['finished'] for x in a.schedule931(t.date(),False))
            print('CodeChef 3/3 on upgrade, optional LeetCode, independent tasks, mixed solves, undo, restart and IST rollover passed')
            with patch.object(a,'send') as out,patch.object(a,'telegram') as tg,patch.object(a,'key94',return_value='key'),patch.object(a,'direct95') as api:
                say('/sam');press('Enable on Free')
                a.store95('SAM/Photos','Image_2024-11-23.jpeg',b'jpg')
                a.store95('SAM/Documents','Exam-Notes.pdf',b'pdf')
                assert 'Recent PDFs' in say('/files help')
                assert 'Choose a file.' in say('/files Image_2024')
                assert '.jpeg' in press('SAM/Photos/Image_2024-11-23.jpeg')
                assert 'two hours' in press('Share link') and 'No link' in press('Cancel')
                assert 'Image_2024-11-23.jpeg' in say('/photos')
                assert 'Exam-Notes.pdf' in say('/pdfs notes')
                assert 'No matching' in say('/photos notes')
                assert not api.called
                print('Telegram file commands, filtered photo and PDF searches, share cancellation and zero provider calls passed')
        finally:os.chdir(prior)



    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            t=a.dt.datetime(2026,12,29,16,16)
            a.now=lambda:t;a.chat='12345';a.token='TEST'
            a.state=dict(events={},todos={},sent={},later={},done={},status={},contests={},feeds={},buttons={},profiles={},prefs94={'ai':False,'keyHash95':a.hashlib.sha256(b'key').hexdigest()},digest='20:00')
            a.vault=Path('files');a.vault.mkdir()
            with patch.object(a,'send') as out,patch.object(a,'telegram') as tg,patch.object(a,'key94',return_value='key'),patch.object(a,'direct95') as api:
                def upload966(name,mid,body=b'upload-fixture',**opts):
                    tg.return_value=dict(file_path='documents/fixture.bin',file_size=len(body))
                    api.side_effect=None;api.return_value=io.BytesIO(body)
                    ans=say('',message_id=mid,document=dict(file_id='sample',file_name=name),**opts)
                    api.reset_mock()
                    return ans
                def propose966(**opt):
                    args=dict(label='',action='',folder='',name='',task='',date='',time='',minutes=0)
                    args.update(opt)
                    a.state['groq94']={}
                    api.return_value=io.BytesIO(a.json.dumps(dict(choices=[dict(message=dict(content=a.json.dumps(args)))] )).encode())
                ans=upload966('Image_2025_03.jpeg',8801)
                assert 'What’s this photo for?' in ans and 'SAM › Photos' in ans,ans
                src=Path('files/SAM/Photos/Image_2025_03.jpeg')
                assert src.exists()
                assert 'What would you like' in say('College ID photo')
                assert 'Where should' in press('Just save it')
                a.state=a.json.loads(a.file.read_text())
                assert 'Personal › Pictures' in say('Personal/Pictures')
                assert src.exists() and 'What should I call' in press('Rename')
                assert 'Portrait.jpeg' in say('Portrait')
                assert 'Saved Portrait.jpeg' in press('Save')
                assert not src.exists() and Path('files/Personal/Pictures/Portrait.jpeg').read_bytes()==b'upload-fixture'
                assert 'Choose a file' in say('/files College ID')
                assert 'Portrait.jpeg' in press('Personal/Pictures/Portrait.jpeg')
                assert not api.called
                print('Upload-first questions, document photo detection, local description search, restart, safe rename and nested destination passed')
                upload966('One.pdf',8802)
                a.track96(dict(message_id=8803),'bot',out.call_args.args[1])
                upload966('Two.pdf',8804)
                assert 'One.pdf' in say('save',reply_to_message=dict(message_id=8803))
                press('My files');press('Save')
                assert Path('files/One.pdf').exists() and Path('files/SAM/Documents/Two.pdf').exists()
                assert 'Two.pdf' in say('share link',reply_to_message=dict(message_id=8804))
                press('Keep here')
                assert 'Create a link' in press('Save & review link')
                assert 'No link' in press('Cancel') and not api.called
                upload966('One.pdf',8810,b'different')
                press('Just save it');press('My files')
                assert 'couldn’t move' in press('Save')
                assert Path('files/One.pdf').read_bytes()==b'upload-fixture' and Path('files/SAM/Documents/One.pdf').read_bytes()==b'different'
                assert 'Please type a folder path' in say('../outside')
                assert not Path('outside').exists()
                Path('files/Bad').symlink_to(Path.cwd(),target_is_directory=True)
                say('Bad');assert 'couldn’t move' in press('Save')
                assert not Path('One.pdf').exists()
                press('Cancel • keep original')
                print('Original and bot reply targeting, two uploads, sharing confirmation, collision, traversal and symlink safety passed')
                a.state['prefs94']['ai']=True
                say('/sam');press('Enable on Free')
                upload966('ConfidentialFilename.pdf',8820)
                assert not api.called
                propose966(label='Lab record',folder='MTech/Kubernetes',action='remind',name='Experiment 8',task='Submit record',date='2026-12-30',time='08:00')
                ans=say('Idi lab record. MTech/Kubernetes lo Experiment 8 ani save chesi repu morning 8 ki submit cheyamani gurthu chey.')
                assert 'Experiment 8.pdf' in ans and 'Submit record' in ans and '08:00 IST' in ans,ans
                assert 'ConfidentialFilename' not in str(req()) and 'upload-fixture' not in str(req())
                assert not a.state['events']
                assert 'I’ll remind you' in press('Save & remind')
                u=next(iter(a.state['events']))
                f=a.state['details95'][u]['file']
                assert f['name']=='Experiment 8.pdf' and f['folder']=='MTech/Kubernetes'
                assert a.item93(a.library_folder(f['folder']),f).exists()
                assert a.state['events'][u][:3]==['Submit record','2026-12-30','08:00']
                print('Simulated one-message Telugu-English filing and attached reminder, preview, final path and data minimisation passed')
                upload966('Next.pdf',8821)
                assert 'one step' in say('private medical report') and not api.called
                press('Skip description');press('Remind me');press('Keep here')
                assert '08:00 IST' in say('tomorrow 8 am')
                Path('files/SAM/Documents/Next.pdf').write_bytes(b'new version')
                assert 'changed or moved' in press('Save & remind') and len(a.state['events'])==1
                upload966('Last.pdf',8822)
                propose966(folder='../x',action='save')
                assert 'check the name' in say('Please move this') and not Path('x').exists()
                old=a.state['active966']
                t+=a.Delta(minutes=21)
                assert not a.pendingFile966(t,old)
                say('/forget')
                assert not a.state.get('imports966') and Path('files/SAM/Documents/Last.pdf').exists()
                print('Sensitive reply filter, stale file, model path rejection, expiry and forget passed')
        finally:os.chdir(prior)


    with tempfile.TemporaryDirectory() as scratch:
        prior=os.getcwd();os.chdir(scratch)
        try:
            a.vault=Path('files');a.vault.mkdir()
            original=a.store95('','Image_2024-11-23.jpeg',b'first')
            same=a.store95('SAM/Photos','Image_2024-11-23.jpeg',b'second')
            legacy=a.store95('SAM/Documents','Image_2025_03.JPEG',b'third')
            a.store95('SAM/Photos/Extra','Lab.PNG',b'fourth')
            a.store95('MTech','College.HEIC',b'fifth')
            for kind,name in [('video','movie.MOV'),('code','app.py'),('zip','project.zip'),('audio','song.MP3'),('pdf','report.PDF')]:
                a.store95('SAM/Documents',name,b'test')
                assert [f['name'] for f in a.files967(dict(kind=kind))['files']]==[name]
            a.library_folder('SAM/folder.jpg',True)
            (a.vault/'.trash').mkdir()
            (a.vault/'.trash/gone.jpeg').write_bytes(b'trash')
            (a.vault/'alias').symlink_to('SAM')
            (a.vault/'alias.jpeg').symlink_to(original['name'])
            paths=lambda f:{(x['folder'],x['name']) for x in f['files']}
            data=a.files967(dict(folder='',kind='image'))
            assert not data['limited'] and len(data['files'])==5 and data['folders']==[]
            assert paths(data)=={('',original['name']),('SAM/Photos',same['name']),('SAM/Documents',legacy['name']),('SAM/Photos/Extra','Lab.PNG'),('MTech','College.HEIC')}
            assert len(a.files967(dict(folder='SAM',kind='image'))['files'])==3
            assert paths(a.files967(dict(folder='SAM/Photos',kind='image',text='LAB')))=={('SAM/Photos/Extra','Lab.PNG')}
            assert [x['name'] for x in a.files967(dict(folder='',kind=''))['files']]==[original['name']]
            assert data['used']==a.file_list('')['used'] and data['total']==150_000_000_000
            assert len(a.find94({'text':'Image_'})['rows'])==3
            for bad in ('../','alias','/','SAM/../SAM'):
                reject(lambda:a.files967(dict(folder=bad,kind='image')))
            reject(lambda:a.files967(dict(folder='',kind='invalid')))
            print('Recursive type filters, scoped folders, mixed-case extensions, capacity, hidden and linked items passed')
            from unittest.mock import MagicMock
            match=next(x for x in data['files'] if x['id']==same['id'])
            w=MagicMock();w.headers={};w.wfile=io.BytesIO()
            a.preview93(w,match)
            assert w.wfile.getvalue()==b'second'
            reject(lambda:a.preview93(w,dict(match,folder='')))
            with patch.object(a,'make_share93',side_effect=lambda o,p:p[0].read_bytes()):
                assert a.batch93(dict(action='share',folder=match['folder'],items=[match]))==b'second'
            a.batch93(dict(action='rename',folder=match['folder'],name='Edited.jpg',items=[match]))
            assert (a.vault/original['name']).read_bytes()==b'first'
            assert (a.vault/'SAM/Photos/Edited.jpg').read_bytes()==b'second'
            print('Duplicate filenames in separate folders, nested preview, share source and rename passed')
            with patch.object(a,'telegram',return_value={'file_path':'photos/file_10.jpg'}),patch.object(a,'direct95') as api:
                def photo967(content,**kw):
                    api.return_value=io.BytesIO(content)
                    return a.incoming95(dict(date=int(a.dt.datetime(2026,12,29,16,24,30,tzinfo=a.IST).timestamp()),photo=[dict(file_id='id',file_unique_id='AQADexample',**kw)]))
                f=photo967(b'photo')
                assert f['folder']=='SAM/Photos' and f['name']=='Photo 2026-12-29 16-24-30.jpg'
                assert photo967(b'photo')==f
                assert photo967(b'other')['name']=='Photo 2026-12-29 16-24-30 (2).jpg'
                assert photo967(b'new',file_name='Camera.JPG')['name']=='Camera.JPG'
                assert len(a.files967(dict(folder='',kind='image'))['files'])==8
            print('Unnamed Telegram photos, IST timestamps, repeat delivery, same-second collisions and supplied names passed')
        finally:os.chdir(prior)
