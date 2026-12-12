import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { StatusBar } from 'expo-status-bar';
import * as Location from 'expo-location';

// Point to your AirAware Python backend (use 10.0.2.2 for Android emulator or LAN IP for physical phone)
const API_BASE = 'http://127.0.0.1:8080';

const TABS = ['Monitor', 'Predict', 'Understand', 'Health'];

export default function App() {
  const [tab, setTab] = useState('Monitor');
  const [city, setCity] = useState('Pune');
  const [coords, setCoords] = useState({ lat: 18.5204, lon: 73.8567 });
  const [profile, setProfile] = useState('general');
  const [query, setQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  const fetchAirQuality = async (c = city, lt = coords.lat, ln = coords.lon, prof = profile) => {
    setLoading(true);
    try {
      const url = `${API_BASE}/api/air-quality?city=${encodeURIComponent(c)}&lat=${lt}&lon=${ln}&profile=${prof}&hours=24`;
      const res = await fetch(url);
      const json = await res.json();
      setData(json);
    } catch (e) {
      console.warn('AirAware API unreachable:', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAirQuality();
  }, [profile]);

  const handleUseGps = async () => {
    const { status } = await Location.requestForegroundPermissionsAsync();
    if (status !== 'granted') return;
    const loc = await Location.getCurrentPositionAsync({});
    setCity('My GPS Location');
    setCoords({ lat: loc.coords.latitude, lon: loc.coords.longitude });
    fetchAirQuality('My GPS Location', loc.coords.latitude, loc.coords.longitude, profile);
  };

  const handleSearch = async (text) => {
    setQuery(text);
    if (!text.trim()) {
      setSearchResults([]);
      return;
    }
    try {
      const res = await fetch(`${API_BASE}/api/cities?q=${encodeURIComponent(text)}`);
      const json = await res.json();
      setSearchResults(json.cities || []);
    } catch {
      setSearchResults([]);
    }
  };

  const selectCity = (item) => {
    setCity(item.name);
    setCoords({ lat: item.lat, lon: item.lon });
    setQuery('');
    setSearchResults([]);
    fetchAirQuality(item.name, item.lat, item.lon, profile);
  };

  const aqiColor = data?.aqi?.category?.color || '#38bdf8';

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar style="light" />
      <View style={styles.header}>
        <Text style={styles.brand}>AirAware Mobile</Text>
        <TouchableOpacity style={styles.gpsBtn} onPress={handleUseGps}>
          <Text style={styles.gpsText}>GPS</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.searchWrap}>
        <TextInput
          style={styles.searchInput}
          placeholder="Search city..."
          placeholderTextColor="#94a3b8"
          value={query}
          onChangeText={handleSearch}
        />
      </View>

      {searchResults.length > 0 && (
        <View style={styles.dropdown}>
          {searchResults.slice(0, 5).map((item, idx) => (
            <TouchableOpacity key={idx} style={styles.dropItem} onPress={() => selectCity(item)}>
              <Text style={styles.dropText}>{item.name}, {item.country}</Text>
            </TouchableOpacity>
          ))}
        </View>
      )}

      <ScrollView contentContainerStyle={styles.scroll}>
        {loading || !data ? (
          <ActivityIndicator size="large" color="#38bdf8" style={{ marginTop: 40 }} />
        ) : (
          <>
            {tab === 'Monitor' && (
              <>
                <View style={[styles.card, { borderColor: aqiColor }]}>
                  <Text style={styles.eyebrow}>{data.source_mode}</Text>
                  <Text style={styles.cityTitle}>{data.location.name}</Text>
                  <Text style={[styles.aqiBig, { color: aqiColor }]}>{data.aqi.aqi}</Text>
                  <Text style={[styles.catBadge, { color: aqiColor }]}>{data.aqi.category.level}</Text>
                  <Text style={styles.summary}>{data.aqi.category.summary}</Text>
                  <Text style={styles.meta}>
                    Dominant: {data.aqi.dominant_label} · Wind: {data.weather.wind_speed} km/h · {data.weather.temperature}°C
                  </Text>
                </View>

                <View style={styles.card}>
                  <Text style={styles.cardTitle}>Contributing Pollution Factors</Text>
                  {data.sources.map((s) => (
                    <View key={s.source} style={styles.barRow}>
                      <View style={styles.barTop}>
                        <Text style={styles.whiteText}>{s.source}</Text>
                        <Text style={styles.whiteText}>{s.share_pct}%</Text>
                      </View>
                      <View style={styles.track}>
                        <View style={[styles.fill, { width: `${s.share_pct}%`, backgroundColor: s.color }]} />
                      </View>
                    </View>
                  ))}
                </View>

                <View style={styles.card}>
                  <Text style={styles.cardTitle}>Pollutant Breakdown</Text>
                  {data.pollutants.map((p) => (
                    <View key={p.key} style={styles.pollRow}>
                      <Text style={styles.whiteText}>{p.name} ({p.full_name})</Text>
                      <Text style={styles.accentText}>{p.value} {p.unit} · AQI {p.sub_aqi}</Text>
                    </View>
                  ))}
                </View>
              </>
            )}

            {tab === 'Predict' && (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>24h ML Air Quality Forecast</Text>
                <Text style={styles.summary}>
                  Trend: {data.forecast.summary.trend} · Best Window: {data.forecast.summary.best_outdoor_window.hour_label} (AQI {data.forecast.summary.best_outdoor_window.aqi})
                </Text>
                {data.forecast.points.slice(0, 12).map((pt) => (
                  <View key={pt.step} style={styles.pollRow}>
                    <Text style={styles.whiteText}>{pt.time_label}</Text>
                    <Text style={{ color: pt.color, fontWeight: '700' }}>
                      AQI {pt.aqi} ({pt.pm2_5} µg/m³)
                    </Text>
                  </View>
                ))}
              </View>
            )}

            {tab === 'Understand' && (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>Understand Pollutants &amp; Sources</Text>
                {data.pollutants.map((p) => (
                  <View key={p.key} style={{ marginBottom: 14 }}>
                    <Text style={styles.accentText}>{p.name} — WHO Limit: {p.who_guideline}</Text>
                    <Text style={styles.summary}>Origin: {p.origin}</Text>
                    <Text style={styles.meta}>Impact: {p.impact}</Text>
                  </View>
                ))}
              </View>
            )}

            {tab === 'Health' && (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>Personalized Health Advisor</Text>
                <View style={styles.profileRow}>
                  {Object.entries(data.profiles).map(([k, v]) => (
                    <TouchableOpacity
                      key={k}
                      style={[styles.profChip, profile === k && styles.profChipActive]}
                      onPress={() => setProfile(k)}
                    >
                      <Text style={styles.whiteText}>{v.label}</Text>
                    </TouchableOpacity>
                  ))}
                </View>
                <Text style={styles.accentText}>
                  Risk Tier: {data.health.risk_tier} · Safe Outdoor: {data.health.safe_outdoor_minutes} min
                </Text>
                <Text style={styles.summary}>Mask: {data.health.mask_recommendation}</Text>
                <Text style={styles.summary}>{data.health.exercise_advice}</Text>
                {data.health.action_checklist.map((item, i) => (
                  <Text key={i} style={styles.meta}>✓ {item}</Text>
                ))}
              </View>
            )}
          </>
        )}
      </ScrollView>

      <View style={styles.bottomNav}>
        {TABS.map((t) => (
          <TouchableOpacity key={t} onPress={() => setTab(t)} style={styles.navItem}>
            <Text style={[styles.navText, tab === t && styles.navActive]}>{t}</Text>
          </TouchableOpacity>
        ))}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#070d19' },
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', padding: 16 },
  brand: { color: '#f1f5f9', fontSize: 20, fontWeight: '800' },
  gpsBtn: { backgroundColor: '#0ea5e9', paddingHorizontal: 14, paddingVertical: 6, borderRadius: 999 },
  gpsText: { color: '#fff', fontWeight: '700' },
  searchWrap: { paddingHorizontal: 16, marginBottom: 8 },
  searchInput: { backgroundColor: '#0f172a', color: '#f1f5f9', borderRadius: 12, padding: 12, borderWidth: 1, borderColor: '#1e293b' },
  dropdown: { marginHorizontal: 16, backgroundColor: '#0f172a', borderRadius: 12, borderWidth: 1, borderColor: '#334155' },
  dropItem: { padding: 12, borderBottomWidth: 1, borderBottomColor: '#1e293b' },
  dropText: { color: '#f1f5f9' },
  scroll: { padding: 16, paddingBottom: 80, gap: 14 },
  card: { backgroundColor: '#0f172a', borderRadius: 18, padding: 18, borderWidth: 1, borderColor: '#1e293b' },
  eyebrow: { color: '#38bdf8', fontSize: 11, fontWeight: '700', textTransform: 'uppercase' },
  cityTitle: { color: '#f1f5f9', fontSize: 24, fontWeight: '800', marginTop: 2 },
  aqiBig: { fontSize: 54, fontWeight: '900', marginVertical: 4 },
  catBadge: { fontSize: 16, fontWeight: '700', marginBottom: 6 },
  summary: { color: '#cbd5e1', fontSize: 14, marginBottom: 8 },
  meta: { color: '#94a3b8', fontSize: 12, marginTop: 4 },
  cardTitle: { color: '#f1f5f9', fontSize: 17, fontWeight: '700', marginBottom: 12 },
  barRow: { marginBottom: 10 },
  barTop: { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 4 },
  track: { height: 8, backgroundColor: '#1e293b', borderRadius: 999, overflow: 'hidden' },
  fill: { height: '100%', borderRadius: 999 },
  pollRow: { flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: '#1e293b' },
  whiteText: { color: '#f1f5f9', fontSize: 13 },
  accentText: { color: '#38bdf8', fontSize: 13, fontWeight: '700' },
  profileRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 },
  profChip: { paddingHorizontal: 10, paddingVertical: 6, borderRadius: 999, backgroundColor: '#1e293b' },
  profChipActive: { backgroundColor: '#10b981' },
  bottomNav: { flexDirection: 'row', justifyContent: 'space-around', backgroundColor: '#0f172a', paddingVertical: 12, borderTopWidth: 1, borderTopColor: '#1e293b' },
  navItem: { paddingHorizontal: 10 },
  navText: { color: '#94a3b8', fontWeight: '600' },
  navActive: { color: '#38bdf8', fontWeight: '800' },
});
