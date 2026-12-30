import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator, Alert, FlatList, Linking, Modal, Platform, Pressable,
  SafeAreaView, ScrollView, StatusBar, StyleSheet, Switch, Text, TextInput, View,
} from 'react-native';
import * as SecureStore from 'expo-secure-store';
import * as Location from 'expo-location';
import { translations, languages } from './src/i18n';
import catalog from './src/catalog.json';
import districts from './src/districts.json';

const VARIANT = process.env.EXPO_PUBLIC_APP_VARIANT || 'all';
const DEFAULT_API = process.env.EXPO_PUBLIC_API_URL || 'http://127.0.0.1:8080';
const TOKEN_KEY = 'yantrasaathi.demo.token';
const BASE_KEY = 'yantrasaathi.demo.base';
const INR = n => `₹${(Number(n || 0) / 100).toFixed(2)}`;
const dayAt = offset => new Date(Date.now() + 19800000 + offset * 86400000).toISOString().slice(0, 10);
const fmtTime = s => `${new Date(new Date(s).getTime()+19800000).toISOString().slice(0,16).replace('T',' ')} IST`;
const freshProfile = () => ({ name: '', mobile: '', aadhaar4: '', address: '', pin: '',
  state: 'Karnataka', district: 'Bengaluru Urban', land_acres: '', income: '',
  category: 'Not disclosed', gender: 'Not disclosed', fpo: false, consent: false });

function Button({ title, onPress, secondary = false, disabled = false }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={title} disabled={disabled}
    onPress={onPress} style={[styles.button, secondary && styles.secondary, disabled && styles.disabled]}>
    <Text style={[styles.buttonText, secondary && styles.secondaryText]}>{title}</Text>
  </Pressable>;
}
function Field({ label, value, onChangeText, numeric = false, secret = false, multiline = false }) {
  return <View style={styles.field}><Text style={styles.label}>{label}</Text>
    <TextInput accessibilityLabel={label} style={[styles.input, multiline && { minHeight: 75 }]}
      value={String(value ?? '')} onChangeText={onChangeText} keyboardType={numeric ? 'decimal-pad' : 'default'}
      secureTextEntry={secret} multiline={multiline} autoCapitalize="none" /></View>;
}
function Select({ label, value, choices, onChange, t }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const normalized = choices.map(c => typeof c === 'string' ? { value: c, label: c } : c);
  const shown = normalized.find(c => c.value === value);
  return <View style={styles.field}><Text style={styles.label}>{label}</Text>
    <Pressable accessibilityRole="button" onPress={() => { setQuery(''); setOpen(true); }} style={styles.input}>
      <Text style={styles.body}>{shown?.label || value || t('all')} ▾</Text>
    </Pressable>
    <Modal visible={open} animationType="slide" onRequestClose={() => setOpen(false)}>
      <SafeAreaView style={styles.page}><View style={styles.content}>
        <Text style={styles.heading}>{label}</Text>
        <Field label={t('search')} value={query} onChangeText={setQuery} />
        <Button secondary title={t('close')} onPress={() => setOpen(false)} />
      </View><FlatList keyboardShouldPersistTaps="handled"
        data={normalized.filter(c => c.label.toLowerCase().includes(query.toLowerCase()))}
        keyExtractor={c => String(c.value)} renderItem={({ item }) =>
          <Pressable style={styles.choice} onPress={() => { onChange(item.value); setOpen(false); }}>
            <Text style={styles.body}>{item.label}</Text></Pressable>} />
      </SafeAreaView></Modal>
  </View>;
}
function Toggle({ label, value, onChange }) {
  return <View style={styles.toggle}><Text style={[styles.body, { flex: 1 }]}>{label}</Text>
    <Switch accessibilityLabel={label} value={!!value} onValueChange={onChange} trackColor={{ true: '#197847' }} /></View>;
}
function Card({ children }) { return <View style={styles.card}>{children}</View>; }

export default function App() {
  const [lang, setLang] = useState('en');
  const t = key => translations[lang]?.[key] || translations.en[key] || key;
  const [base, setBase] = useState(DEFAULT_API);
  const [loginMobile, setLoginMobile] = useState('');
  const [otp, setOtp] = useState('');
  const [totp, setTotp] = useState('');
  const [challenge, setChallenge] = useState('');
  const [token, setToken] = useState('');
  const [user, setUser] = useState(null);
  const [tab, setTab] = useState('home');
  const [busy, setBusy] = useState(false);
  const [machines, setMachines] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [stats, setStats] = useState(null);
  const [profile, setProfile] = useState(freshProfile());
  const [filter, setFilter] = useState({ date: dayAt(1), hour: '9', hours: '1',
    acres: '1', mode: 'pickup', address: '', lat: '12.9716', lng: '77.5946',
    radius: '50', type: '', centre: '' });
  const [selected, setSelected] = useState(null);
  const [quote, setQuote] = useState(null);
  const [requestKey, setRequestKey] = useState('');
  const [editMachine, setEditMachine] = useState(null);
  const [policy, setPolicy] = useState(null);
  const [booting, setBooting] = useState(true);
  const money = n => INR(n);
  const typeLabel = id => t(`machine_${id}`);
  const changeFilter = (key, value) => { setFilter(f => ({ ...f, [key]: value })); setQuote(null); };
  const changeProfile = (key, value) => setProfile(p => ({ ...p, [key]: value }));
  const openLink = async url => { try { await Linking.openURL(url); } catch { Alert.alert(t('error'), t('linkError')); } };

  async function api(path, method = 'GET', body, overrideToken = token) {
    const url = base.replace(/\/+$/, '');
    const localHttp = /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(url);
    if (!/^https:\/\//i.test(url) && !localHttp) throw new Error('Use HTTPS for staging and production APIs. HTTP is allowed only for local development.');
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(`${url}${path}`, { method, signal: controller.signal,
        headers: { 'Content-Type': 'application/json', ...(overrideToken ? { Authorization: `Bearer ${overrideToken}` } : {}) },
        ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || `${t('error')} ${response.status}`);
      return result;
    } finally { clearTimeout(timer); }
  }
  async function run(task) {
    if (busy) return;
    setBusy(true);
    try { await task(); } catch (e) { Alert.alert(t('error'), `${e.message}\n\n${t('demoError')}`); }
    finally { setBusy(false); }
  }
  async function refresh(knownUser = user) {
    const me = knownUser || await api('/me');
    setUser(me);
    const ownerQuery = me.role === 'customer' ? '' : '?own=1';
    const [ms, bs] = await Promise.all([api(`/machines${ownerQuery}`), api('/bookings')]);
    setMachines(ms); setJobs(bs);
    if (me.role === 'admin') {
      const data = await api('/admin'); setStats(data); setPolicy(data.policy);
    }
  }
  useEffect(() => {
    (async () => {
      try {
        const [saved, savedBase, savedLang] = await Promise.all([
          SecureStore.getItemAsync(TOKEN_KEY), SecureStore.getItemAsync(BASE_KEY),
          SecureStore.getItemAsync('yantrasaathi.lang')]);
        if (savedBase) setBase(savedBase);
        if (savedLang && translations[savedLang]) setLang(savedLang);
        if (saved) setToken(saved);
      } catch { /* A fresh sign-in is safe if secure storage is unavailable. */ }
      finally { setBooting(false); }
    })();
  }, []);
  useEffect(() => {
    if (!token || booting) return;
    let cancelled = false;
    (async () => {
      setBusy(true);
      try {
        const me = await api('/me');
        if (VARIANT !== 'all' && me.role !== VARIANT) throw new Error(t('wrongRole'));
        if (cancelled) return;
        setUser(me);
        setProfile({ ...freshProfile(), ...me.profile, name: me.name, mobile: me.mobile });
        await refresh(me);
      } catch (e) {
        if (!cancelled) { setToken(''); setUser(null); await SecureStore.deleteItemAsync(TOKEN_KEY);
          Alert.alert(t('error'), e.message); }
      } finally { if (!cancelled) setBusy(false); }
    })();
    return () => { cancelled = true; };
  }, [token, booting]);
  async function requestOtp() {
    const result = await api('/auth/request-otp', 'POST', { mobile: loginMobile }, '');
    setChallenge(result.challenge_id);
    setOtp(result.test_otp || '');
    Alert.alert('Staging sign-in', result.message || 'Enter the test code for this enrolled account.');
  }
  async function signIn() {
    const result = await api('/auth/verify-otp', 'POST',
      { mobile: loginMobile, challenge_id: challenge, otp, ...(totp ? { totp } : {}) }, '');
    await SecureStore.setItemAsync(BASE_KEY, base);
    await SecureStore.setItemAsync(TOKEN_KEY, result.token);
    setOtp(''); setTotp(''); setChallenge(''); setToken(result.token); setTab('home');
  }
  async function logout() {
    try { await api('/logout', 'POST', {}); } finally {
      await SecureStore.deleteItemAsync(TOKEN_KEY); setToken(''); setUser(null);
      setMachines([]); setJobs([]); setStats(null); setQuote(null); setSelected(null);
    }
  }
  async function locate() {
    const { status } = await Location.requestForegroundPermissionsAsync();
    if (status !== 'granted') { Alert.alert(t('location'), t('locationDenied')); return; }
    const pos = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
    setFilter(f => ({ ...f, lat: String(pos.coords.latitude), lng: String(pos.coords.longitude) }));
    setQuote(null);
  }
  async function searchMachines() {
    const params = Object.entries(filter).filter(([k, v]) =>
      ['date','hour','hours','lat','lng','radius','type','centre'].includes(k) && v !== '')
      .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`).join('&');
    setMachines(await api(`/machines?${params}`)); setSelected(null); setQuote(null);
  }
  const bookingPayload = () => ({ ...filter, machine_id: selected?.id });
  async function getQuote() {
    const result = await api('/quote', 'POST', bookingPayload());
    setQuote(result);
    setRequestKey(`mobile-${Date.now()}-${Math.random().toString(36).slice(2)}`);
  }
  async function confirmBooking() {
    if (!quote) return;
    const booking = await api('/bookings', 'POST', { ...bookingPayload(),
      request_key: requestKey, expected_total_paise: quote.quote.total_paise });
    Alert.alert(t('booked'), booking.id); setQuote(null); setSelected(null); setTab('bookings');
    await refresh();
  }


  function renderCustomer() {
    return <>
      <Text style={styles.heading}>{t('findMachines')}</Text>
      <Card><Text style={styles.note}>{t('locationNote')}</Text>
        <Button secondary title={t('useLocation')} disabled={busy} onPress={() => run(locate)} />
        <View style={styles.row}><View style={styles.flex}><Field label={t('latitude')} numeric value={filter.lat}
          onChangeText={v => changeFilter('lat', v)} /></View><View style={styles.flex}>
          <Field label={t('longitude')} numeric value={filter.lng} onChangeText={v => changeFilter('lng', v)} /></View></View>
        <Field label={t('radius')} numeric value={filter.radius} onChangeText={v => changeFilter('radius', v)} />
        <Select t={t} label={t('machineType')} value={filter.type}
          choices={[{ value: '', label: t('all') }, ...catalog.map(m => ({ value: m.id, label: typeLabel(m.id) }))]}
          onChange={v => changeFilter('type', v)} />
        <Select t={t} label={t('centre')} value={filter.centre}
          choices={[{ value: '', label: t('all') }, ...[...new Set(machines.map(m => m.centre))].map(c => ({ value: c, label: c }))]}
          onChange={v => changeFilter('centre', v)} />
        <Select t={t} label={t('date')} value={filter.date} choices={Array.from({ length: 14 }, (_, i) => dayAt(i))}
          onChange={v => changeFilter('date', v)} />
        <Field label={t('startHour')} numeric value={filter.hour} onChangeText={v => changeFilter('hour', v)} />
        <Field label={t('hours')} numeric value={filter.hours} onChangeText={v => changeFilter('hours', v)} />
        <Field label={t('acresWork')} numeric value={filter.acres} onChangeText={v => changeFilter('acres', v)} />
        <Select t={t} label={t('fulfilment')} value={filter.mode}
          choices={['pickup','delivery'].map(v => ({ value: v, label: t(v) }))}
          onChange={v => changeFilter('mode', v)} />
        {filter.mode === 'delivery' && <Field label={t('deliveryAddress')} multiline value={filter.address}
          onChangeText={v => changeFilter('address', v)} />}
        <Button title={t('searchAvailable')} disabled={busy} onPress={() => run(searchMachines)} />
      </Card>
      {!machines.length && <Text style={styles.note}>{t('noMachines')}</Text>}
      {machines.map(m => <Card key={m.id}>
        <Text style={styles.subheading}>{typeLabel(m.type)}</Text>
        <Text style={styles.body}>{m.title} · {m.centre}</Text>
        <Text style={styles.price}>{money(m.rate_paise)} / {t('perHour')}</Text>
        <Text style={styles.body}>{m.distance_km} {t('kmAway')} · {t('delivery')}: {money(m.delivery_paise)}</Text>
        <Text style={styles.note}>{m.details}</Text>
        <Button secondary title={t('viewMap')} onPress={() => openLink(`https://www.google.com/maps/search/?api=1&query=${m.lat},${m.lng}`)} />
        <Button title={selected?.id === m.id ? t('selected') : t('selectMachine')} disabled={busy}
          onPress={() => { setSelected(m); setQuote(null); }} />
      </Card>)}
      {selected && <Card><Text style={styles.subheading}>{t('pricePreview')}: {selected.title}</Text>
        <Button title={t('getQuote')} disabled={busy} onPress={() => run(getQuote)} />
        {quote && <>
          <Text style={styles.body}>{t('rental')}: {money(quote.quote.base_paise)}</Text>
          <Text style={styles.body}>{t('tier')}: {t(quote.quote.tier)} × {quote.quote.factor}</Text>
          <Text style={styles.body}>{t('discount')}: −{money(quote.quote.discount_paise)} ({quote.quote.discount_percent}%)</Text>
          <Text style={styles.body}>{t('delivery')}: {money(quote.quote.delivery_paise)}</Text>
          <Text style={styles.price}>{t('total')}: {money(quote.quote.total_paise)}</Text>
          <Text style={styles.note}>{t('quoteNote')}</Text>
          <Button title={t('confirmBooking')} disabled={busy} onPress={() => run(confirmBooking)} />
        </>}
      </Card>}
    </>;
  }
  function renderProfile() {
    return <><Text style={styles.heading}>{t('registration')}</Text>
      <Text style={styles.note}>{t('privacyIntro')}</Text><Card>
        <Field label={t('name')} value={profile.name} onChangeText={v => changeProfile('name', v)} />
        <Field label={t('mobile')} numeric value={profile.mobile} onChangeText={v => changeProfile('mobile', v)} />
        <Field label={t('aadhaar')} numeric value={profile.aadhaar4} onChangeText={v => changeProfile('aadhaar4', v)} />
        <Field label={t('address')} multiline value={profile.address} onChangeText={v => changeProfile('address', v)} />
        <Field label={t('pinCode')} numeric value={profile.pin} onChangeText={v => changeProfile('pin', v)} />
        <Select t={t} label={t('state')} value={profile.state} choices={Object.keys(districts)}
          onChange={v => setProfile(p => ({ ...p, state: v, district: districts[v][0] }))} />
        <Select t={t} label={t('district')} value={profile.district} choices={districts[profile.state] || []}
          onChange={v => changeProfile('district', v)} />
        <Field label={t('land')} numeric value={profile.land_acres} onChangeText={v => changeProfile('land_acres', v)} />
        <Field label={t('income')} value={profile.income} onChangeText={v => changeProfile('income', v)} />
        <Select t={t} label={t('category')} value={profile.category}
          choices={['Not disclosed','General','OBC','SC','ST'].map(v => ({ value: v, label: t(v) }))}
          onChange={v => changeProfile('category', v)} />
        <Select t={t} label={t('gender')} value={profile.gender}
          choices={['Not disclosed','Woman','Man','Other'].map(v => ({ value: v, label: t(v) }))}
          onChange={v => changeProfile('gender', v)} />
        <Toggle label={t('fpo')} value={profile.fpo} onChange={v => changeProfile('fpo', v)} />
        <Toggle label={t('consent')} value={profile.consent} onChange={v => changeProfile('consent', v)} />
        <Button title={t('save')} disabled={busy} onPress={() => run(async () => {
          const me = await api('/me', 'PUT', profile); setUser(me); setQuote(null);
          Alert.alert(t('saved'), t('demoEligibility'));
        })} />
        <Button secondary title={t('deleteAccount')} disabled={busy} onPress={() => Alert.alert(
          t('deleteAccount'), t('deleteWarning'), [{ text: t('close'), style: 'cancel' },
            { text: t('deleteAccount'), style: 'destructive', onPress: () => run(async () => {
              await api('/me', 'DELETE', {}); await SecureStore.deleteItemAsync(TOKEN_KEY);
              setUser(null); setToken(''); setProfile(freshProfile()); setQuote(null);
            }) }])} />
      </Card></>;
  }
  async function action(job, verb, rating) {
    await api(`/bookings/${job.id}`, 'PATCH', { action: verb, ...(rating ? { rating } : {}) });
    await refresh();
  }
  function renderBookings() {
    return <><Text style={styles.heading}>{t('bookings')}</Text>
      {!jobs.length && <Text style={styles.note}>{t('noBookings')}</Text>}
      {jobs.map(job => <Card key={job.id}>
        <Text style={styles.subheading}>{job.id}</Text>
        <Text style={styles.body}>{typeLabel(job.type)} · {job.title}</Text>
        <Text style={styles.body}>{t('status')}: {t(job.status)}</Text>
        <Text style={styles.body}>{fmtTime(job.start)} → {fmtTime(job.end)}</Text>
        <Text style={styles.body}>{job.hours} {t('perHour')} · {job.acres} {t('acres')} · {t(job.mode)}</Text>
        <Text style={styles.price}>{money(job.quote.total_paise)}</Text>
        {job.address ? <Text style={styles.body}>{job.address}</Text> : null}
        {user.role !== 'customer' && <Text style={styles.body}>{job.farmer_name} · {job.farmer_mobile}</Text>}
        {user.role === 'owner' && <Button secondary title={t('callFarmer')}
          onPress={() => openLink(`tel:+91${job.farmer_mobile}`)} />}
        {user.role === 'customer' && ['requested','accepted'].includes(job.status) &&
          <Button secondary title={t('cancel')} disabled={busy} onPress={() => Alert.alert(t('cancel'), t('cancelConfirm'),
            [{ text: t('close'), style: 'cancel' }, { text: t('cancel'), onPress: () => run(() => action(job, 'cancel')) }])} />}
        {user.role === 'customer' && job.status === 'in_use' &&
          <Button title={t('returnMachine')} disabled={busy} onPress={() => run(() => action(job, 'return'))} />}
        {user.role === 'customer' && job.status === 'completed' && job.rating == null &&
          <View style={styles.row}>{[1,2,3,4,5].map(n => <Pressable key={n}
            accessibilityRole="button" accessibilityLabel={`${n} ${t('stars')}`}
            style={styles.star} disabled={busy} onPress={() => run(() => action(job, 'rate', n))}>
            <Text style={styles.body}>{n}★</Text></Pressable>)}</View>}
        {job.rating != null && <Text style={styles.body}>{job.rating} / 5 ★</Text>}
        {user.role === 'owner' && job.status === 'requested' && <>
          <Button title={t('accept')} disabled={busy} onPress={() => run(() => action(job, 'accept'))} />
          <Button secondary title={t('reject')} disabled={busy} onPress={() => run(() => action(job, 'reject'))} />
        </>}
        {user.role === 'owner' && job.status === 'accepted' &&
          <Button title={t('startJob')} disabled={busy} onPress={() => run(() => action(job, 'start'))} />}
        {user.role === 'owner' && job.status === 'return_requested' &&
          <Button title={t('confirmReturn')} disabled={busy} onPress={() => run(() => action(job, 'complete'))} />}
      </Card>)}
    </>;
  }
  function renderHelp() {
    const p = user?.profile || profile;
    const priority = ['SC','ST'].includes(p.category) || p.gender === 'Woman';
    return <><Text style={styles.heading}>{t('help')}</Text>
      <Card><Text style={styles.subheading}>{t('eligibility')}</Text>
        <Text style={styles.body}>{p.land_acres && p.consent ? t('eligibleDemo') : t('registerFirst')}</Text>
        <Text style={styles.body}>{priority ? t('priorityEligible') : p.fpo ? t('fpoEligible') : t('standardRate')}</Text>
        <Text style={styles.note}>{t('demoEligibility')}</Text>
      </Card><Card><Text style={styles.subheading}>{t('documents')}</Text>
        <Text style={styles.body}>{t('documentsBody')}</Text>
      </Card><Card><Text style={styles.subheading}>{t('guide')}</Text>
        <Text style={styles.body}>{t('guideBody')}</Text>
      </Card><Card><Text style={styles.subheading}>{t('support')}</Text>
        <Button title={t('callSupport')} onPress={() => openLink('tel:+919845219722')} />
        <Button secondary title="srt@silverrupee.org" onPress={() => openLink('mailto:srt@silverrupee.org')} />
        <Button secondary title={t('officialPortal')} onPress={() => openLink('https://raitamitra.karnataka.gov.in/')} />
        <Text style={styles.note}>{t('independent')}</Text>
      </Card></>;
  }


  function renderOwner() {
    const ownerJobs = jobs.filter(j => !['cancelled','rejected'].includes(j.status));
    return <><Text style={styles.heading}>{t('owner')}</Text>
      <Card><Text style={styles.subheading}>{t('ownerSummary')}</Text>
        <Text style={styles.body}>{t('machines')}: {machines.length} · {t('bookings')}: {jobs.length}</Text>
        <Text style={styles.price}>{t('bookingValue')}: {money(ownerJobs.reduce((s, j) => s + j.quote.total_paise, 0))}</Text>
        <Text style={styles.note}>{t('notEarnings')}</Text>
        <Button title={t('addMachine')} onPress={() => setEditMachine({ title: '', type: 'tractor', centre: '',
          lat: filter.lat, lng: filter.lng, hourly_inr: '800', delivery_inr: '300', active: true, details: '' })} />
      </Card>
      {machines.map(m => <Card key={m.id}>
        <Text style={styles.subheading}>{typeLabel(m.type)} · {m.title}</Text>
        <Text style={styles.body}>{m.centre} · {money(m.rate_paise)} / {t('perHour')}</Text>
        <Text style={styles.body}>{m.approved ? t('approved') : t('pendingApproval')} · {m.active ? t('active') : t('paused')}</Text>
        <Button secondary title={t('editMachine')} onPress={() => setEditMachine({ ...m,
          active: !!m.active, hourly_inr: String(m.rate_paise/100), delivery_inr: String(m.delivery_paise/100) })} />
      </Card>)}
      {renderBookings()}
    </>;
  }
  function renderMachineModal() {
    if (!editMachine) return null;
    const change = (k, v) => setEditMachine(m => ({ ...m, [k]: v }));
    return <Modal visible animationType="slide" onRequestClose={() => setEditMachine(null)}>
      <SafeAreaView style={styles.page}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={styles.content}>
        <Text style={styles.heading}>{t('machineDetails')}</Text>
        <Select t={t} label={t('machineType')} value={editMachine.type}
          choices={catalog.map(m => ({ value: m.id, label: typeLabel(m.id) }))} onChange={v => change('type', v)} />
        <Field label={t('listingName')} value={editMachine.title} onChangeText={v => change('title', v)} />
        <Field label={t('centre')} value={editMachine.centre} onChangeText={v => change('centre', v)} />
        <Field label={t('latitude')} numeric value={editMachine.lat} onChangeText={v => change('lat', v)} />
        <Field label={t('longitude')} numeric value={editMachine.lng} onChangeText={v => change('lng', v)} />
        <Field label={t('hourlyRate')} numeric value={editMachine.hourly_inr} onChangeText={v => change('hourly_inr', v)} />
        <Field label={t('deliveryRate')} numeric value={editMachine.delivery_inr} onChangeText={v => change('delivery_inr', v)} />
        <Field label={t('details')} multiline value={editMachine.details} onChangeText={v => change('details', v)} />
        <Toggle label={t('active')} value={editMachine.active} onChange={v => change('active', v)} />
        <Text style={styles.note}>{t('approvalNote')}</Text>
        <Button title={t('save')} disabled={busy} onPress={() => run(async () => {
          await api(editMachine.id ? `/machines/${editMachine.id}` : '/machines',
            editMachine.id ? 'PATCH' : 'POST', editMachine);
          setEditMachine(null); await refresh();
        })} />
        <Button secondary title={t('close')} onPress={() => setEditMachine(null)} />
      </ScrollView></SafeAreaView>
    </Modal>;
  }
  function renderAdmin() {
    if (!stats) return <Text style={styles.note}>{t('refresh')}</Text>;
    return <><Text style={styles.heading}>{t('adminDashboard')}</Text>
      <View style={styles.row}><View style={styles.flex}><Card>
        <Text style={styles.price}>{stats.registered}</Text><Text style={styles.body}>{t('registered')}</Text>
      </Card></View><View style={styles.flex}><Card>
        <Text style={styles.price}>{stats.bookings}</Text><Text style={styles.body}>{t('bookings')}</Text>
      </Card></View></View>
      <Card><Text style={styles.subheading}>{t('bookingValue')}: {money(stats.booking_value_paise)}</Text>
        <Text style={styles.note}>{t('notEarnings')}</Text>
        <Text style={styles.body}>{t('pendingApproval')}: {stats.pending_listings}</Text>
        {Object.entries(stats.status_counts).map(([k, v]) => <Text key={k} style={styles.body}>{t(k)}: {v}</Text>)}
      </Card>
      <Card><Text style={styles.subheading}>{t('pricingPolicy')}</Text>
        <Text style={styles.note}>{t('policyNote')}</Text>
        {policy && Object.entries(policy).map(([k, v]) => <Field key={k} label={t(k)} numeric value={v}
          onChangeText={x => setPolicy(p => ({ ...p, [k]: x }))} />)}
        <Button title={t('save')} disabled={busy} onPress={() => run(async () => {
          await api('/admin/policy', 'PUT', policy); await refresh();
        })} />
      </Card>
      <Text style={styles.subheading}>{t('listingApprovals')}</Text>
      {machines.map(m => <Card key={m.id}>
        <Text style={styles.subheading}>{m.title}</Text>
        <Text style={styles.body}>{m.centre} · {money(m.rate_paise)} / {t('perHour')}</Text>
        <Text style={styles.body}>{m.approved ? t('approved') : t('pendingApproval')} · {m.active ? t('active') : t('paused')}</Text>
        <Button secondary title={m.approved ? t('unapprove') : t('approve')} disabled={busy}
          onPress={() => run(async () => {
            await api(`/machines/${m.id}`, 'PATCH', { approved: !m.approved }); await refresh();
          })} />
        <Button secondary title={m.active ? t('pause') : t('activate')} disabled={busy}
          onPress={() => run(async () => {
            await api(`/machines/${m.id}`, 'PATCH', { active: !m.active }); await refresh();
          })} />
      </Card>)}
      <Card><Text style={styles.subheading}>{t('registered')}</Text>
        {stats.users.map(u => <Text key={u.id} style={styles.body}>{u.name} · {t(u.role)} · {u.mobile}</Text>)}
      </Card>
      {renderBookings()}
      <Card><Text style={styles.subheading}>{t('auditLog')}</Text>
        {stats.audit.map(a => <Text key={a.id} style={styles.note}>{fmtTime(a.created)} · {a.action} · {a.target}</Text>)}
      </Card>
    </>;
  }

  if (booting) return <SafeAreaView style={styles.page}><ActivityIndicator size="large" color="#197847" /></SafeAreaView>;
  const navigation = user ? ['home','bookings', ...(user.role === 'customer' ? ['profile'] : []), 'help'] : [];
  return <SafeAreaView style={styles.page}>
    <StatusBar barStyle="dark-content" backgroundColor="#f3f7f1" />
    <View style={styles.header}><Text style={styles.brand}>YantraSaathi</Text>
      <Text style={styles.note}>{user ? `${t(user.role)} · ${user.name}` : t('tagline')}</Text>
    </View>
    <View style={styles.banner}><Text style={styles.bannerText}>{t('demoBanner')}</Text></View>
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={styles.content}>
      <Select t={t} label={t('language')} value={lang} choices={languages} onChange={v => {
        setLang(v); SecureStore.setItemAsync('yantrasaathi.lang', v).catch(() => {});
      }} />
      {!user ? <Card>
        <Text style={styles.heading}>{t('signIn')}</Text>
        <Text style={styles.note}>{t('demoLoginNote')}</Text>
        <Field label={t('apiUrl')} value={base} onChangeText={setBase} />
        <Field label="Registered staging mobile number" numeric value={loginMobile} onChangeText={v => {
          setLoginMobile(v); setChallenge(''); setOtp(''); setTotp('');
        }} />
        {!challenge ? <Button title="Request staging test code" disabled={busy || loginMobile.length !== 10}
          onPress={() => run(requestOtp)} /> : <>
          <Text style={styles.note}>Test accounts only. The server determines your role; it cannot be selected in the app.</Text>
          <Field label="One-time test code" numeric secret value={otp} onChangeText={setOtp} />
          <Field label="Admin authenticator code (admins only)" numeric secret value={totp} onChangeText={setTotp} />
          <Button title={t('signIn')} disabled={busy || otp.length !== 6}
            onPress={() => run(signIn)} />
          <Button secondary title="Request a new code" disabled={busy} onPress={() => run(requestOtp)} />
        </>}
        <Button secondary title={t('help')} onPress={() => setTab(tab === 'help' ? 'home' : 'help')} />
        {tab === 'help' && renderHelp()}
      </Card> : <>
        <View style={styles.tabs}>{navigation.map(v => <Pressable key={v} accessibilityRole="tab"
          accessibilityState={{ selected: tab === v }} style={[styles.tab, tab === v && styles.tabActive]}
          onPress={() => setTab(v)}><Text style={styles.tabText}>{t(v)}</Text></Pressable>)}</View>
        <Button secondary title={t('refresh')} disabled={busy} onPress={() => run(() => refresh())} />
        {tab === 'home' && (user.role === 'customer' ? renderCustomer() : user.role === 'owner' ? renderOwner() : renderAdmin())}
        {tab === 'bookings' && renderBookings()}
        {tab === 'profile' && renderProfile()}
        {tab === 'help' && renderHelp()}
        <Button secondary title={t('signOut')} disabled={busy} onPress={() => run(logout)} />
      </>}
      {busy && <ActivityIndicator size="large" color="#197847" accessibilityLabel={t('loading')} />}
      <Text style={styles.footer}>{t('independent')}</Text>
    </ScrollView>
    {renderMachineModal()}
  </SafeAreaView>;
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: '#f3f7f1', paddingTop: Platform.OS === 'android' ? 24 : 0 },
  content: { padding: 18, paddingBottom: 60, gap: 12 },
  header: { paddingHorizontal: 20, paddingVertical: 14 },
  brand: { fontSize: 28, fontWeight: '800', color: '#165d35' },
  heading: { fontSize: 24, fontWeight: '700', color: '#153e26', marginBottom: 12 },
  subheading: { fontSize: 18, fontWeight: '700', color: '#153e26', marginBottom: 8 },
  body: { fontSize: 16, lineHeight: 25, color: '#233e2f' },
  note: { fontSize: 14, lineHeight: 22, color: '#4e6255', marginBottom: 6 },
  price: { fontSize: 21, fontWeight: '700', color: '#165d35', marginVertical: 8 },
  card: { backgroundColor: '#fff', borderRadius: 16, padding: 18, marginBottom: 14,
    borderWidth: 1, borderColor: '#dbe6d8' },
  field: { marginBottom: 13 },
  label: { fontSize: 15, fontWeight: '600', color: '#233e2f', marginBottom: 6 },
  input: { borderWidth: 1, borderColor: '#a8b8a6', borderRadius: 10, padding: 13,
    minHeight: 50, backgroundColor: '#fff', fontSize: 16, color: '#233e2f' },
  button: { minHeight: 50, padding: 14, backgroundColor: '#176b3c', borderRadius: 10,
    alignItems: 'center', justifyContent: 'center', marginVertical: 5 },
  buttonText: { color: '#fff', fontSize: 16, fontWeight: '700', textAlign: 'center' },
  secondary: { backgroundColor: '#edf4e9', borderWidth: 1, borderColor: '#b1c7aa' },
  secondaryText: { color: '#165d35' }, disabled: { opacity: 0.45 },
  toggle: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 10 },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 9 }, flex: { flex: 1, minWidth: 120 },
  tabs: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 12 },
  tab: { padding: 12, minHeight: 46, borderRadius: 10, backgroundColor: '#e3ecdd' },
  tabActive: { backgroundColor: '#b9dba8' }, tabText: { fontSize: 15, color: '#153e26', fontWeight: '600' },
  choice: { padding: 18, borderBottomWidth: 1, borderBottomColor: '#dbe6d8', minHeight: 52 },
  banner: { backgroundColor: '#fff0c2', padding: 10 },
  bannerText: { color: '#634600', fontSize: 13, textAlign: 'center', fontWeight: '600' },
  star: { padding: 11, minHeight: 46, borderRadius: 8, backgroundColor: '#fff0c2' },
  footer: { fontSize: 12, color: '#4e6255', textAlign: 'center', marginTop: 24 },
});
