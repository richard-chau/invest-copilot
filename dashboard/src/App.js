import React, { useState, useEffect } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

const Dashboard = () => {
  const [account, setAccount] = useState({});
  const [signals, setSignals] = useState([]);
  const [bt, setBt] = useState(null);

  useEffect(() => {
    fetch('http://localhost:8000/api/account').then(r => r.json()).then(setAccount);
    fetch('http://localhost:8000/api/signals').then(r => r.json()).then(setSignals);
    fetch('http://localhost:8000/api/backtest').then(r => r.json()).then(setBt);
  }, []);

  return (
    <div style={{ padding: '20px', fontFamily: 'Arial', backgroundColor: '#f4f7f6', minHeight: '100vh' }}>
      <header style={{ marginBottom: '30px' }}>
        <h1 style={{ color: '#2c3e50' }}>🚀 Invest-Copilot Dashboard</h1>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))', gap: '20px', marginBottom: '30px' }}>
        <div className="card" style={cardStyle}>
          <h3>Equity</h3>
          <p style={valStyle}>${parseFloat(account.equity || 0).toLocaleString()}</p>
        </div>
        <div className="card" style={cardStyle}>
          <h3>Buying Power</h3>
          <p style={valStyle}>${parseFloat(account.buying_power || 0).toLocaleString()}</p>
        </div>
        <div className="card" style={cardStyle}>
          <h3>Daily PnL</h3>
          <p style={{ ...valStyle, color: account.pnl >= 0 ? '#27ae60' : '#e74c3c' }}>
            {account.pnl >= 0 ? '+' : ''}${parseFloat(account.pnl || 0).toFixed(2)}
          </p>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '20px' }}>
        <div className="card" style={cardStyle}>
          <h3>Equity Curve (Backtest)</h3>
          <div style={{ height: '300px' }}>
            {bt && (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={bt.curve}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="timestamp" />
                  <YAxis domain={['auto', 'auto']} />
                  <Tooltip />
                  <Line type="monotone" dataKey="equity" stroke="#3498db" dot={false} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
          <div style={{ marginTop: '10px', display: 'flex', gap: '20px' }}>
            <span><b>Sharpe:</b> {bt?.sharpe}</span>
            <span><b>Max Drawdown:</b> {bt?.mdd}%</span>
          </div>
        </div>

        <div className="card" style={cardStyle}>
          <h3>Live Signals</h3>
          <ul style={{ listStyle: 'none', padding: 0 }}>
            {signals.map(s => (
              <li key={s.symbol} style={{ padding: '10px 0', borderBottom: '1px solid #eee' }}>
                <span style={{ fontWeight: 'bold' }}>{s.symbol}</span> - 
                Momentum: {(s.momentum * 100).toFixed(2)}%
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
};

const cardStyle = {
  backgroundColor: '#fff',
  padding: '20px',
  borderRadius: '10px',
  boxShadow: '0 4px 6px rgba(0,0,0,0.1)'
};

const valStyle = {
  fontSize: '24px',
  fontWeight: 'bold',
  margin: '10px 0'
};

export default Dashboard;
