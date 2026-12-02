import React, { useEffect, useState, useCallback } from "react";
import Card from "../components/Card.jsx";
import Button from "../components/Button.jsx";
import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import { useToast } from "../components/Toast.jsx";
import { api } from "../api/client.js";

/**
 * BotManagement — управление автоматическими ботами
 * 
 * API endpoints:
 * - GET /api/automation/bots — список доступных ботов
 * - GET /api/automation/schedules — активные расписания
 * - POST /api/automation/tasks — запустить бота вручную
 * - GET /api/automation/tasks — история задач
 * - GET /api/automation/health — статус системы
 */

export default function BotManagement() {
  const [bots, setBots] = useState([]);
  const [schedules, setSchedules] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [runningBots, setRunningBots] = useState({});
  const [selectedBot, setSelectedBot] = useState(null);
  const [showRunModal, setShowRunModal] = useState(false);
  const [runParams, setRunParams] = useState({});
  const { toast } = useToast();

  // Загрузка всех данных
  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      const [botsRes, schedulesRes, tasksRes, healthRes] = await Promise.all([
        api.get("/api/automation/bots"),
        api.get("/api/automation/schedules"),
        api.get("/api/automation/tasks?limit=20"),
        api.get("/api/automation/health"),
      ]);
      
      setBots(botsRes.bots || []);
      setSchedules(schedulesRes.schedules || []);
      setTasks(tasksRes.tasks || []);
      setHealth(healthRes);
    } catch (err) {
      toast(`Ошибка загрузки: ${err.message}`, { type: "error" });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadData();
    // Обновляем каждые 5 секунд
    const interval = setInterval(loadData, 5000);
    return () => clearInterval(interval);
  }, [loadData]);

  // Запуск бота вручную
  const handleRunBot = async (botName) => {
    try {
      setRunningBots(prev => ({ ...prev, [botName]: true }));
      await api.post("/api/automation/tasks", {
        bot_name: botName,
        parameters: runParams,
      });
      toast(`Бот "${botName}" запущен`, { type: "success" });
      setShowRunModal(false);
      setRunParams({});
      setTimeout(loadData, 1000);
    } catch (err) {
      toast(`Ошибка: ${err.message}`, { type: "error" });
    } finally {
      setRunningBots(prev => ({ ...prev, [botName]: false }));
    }
  };

  if (loading) {
    return (
      <div style={{ padding: 24 }}>
        <p>Загрузка...</p>
      </div>
    );
  }

  return (
    <div style={{ padding: 24, maxWidth: 1400, margin: "0 auto" }}>
      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ fontSize: 28, fontWeight: 700, marginBottom: 4 }}>Управление ботами</h1>
        <p style={{ color: "#666", fontSize: 14 }}>
          Автоматические задачи по расписанию или запуск вручную
        </p>
      </div>

      {/* Health Status */}
      {health && (
        <Card title="Статус системы" style={{ marginBottom: 24 }}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 16 }}>
            <div>
              <div style={{ fontSize: 12, color: "#666", marginBottom: 4 }}>Планировщик</div>
              <div style={{ fontSize: 16, fontWeight: 600, color: health.scheduler === "running" ? "#22c55e" : "#ef4444" }}>
                {health.scheduler === "running" ? "✓ Работает" : "✗ Остановлен"}
              </div>
            </div>
            <div>
              <div style={{ fontSize: 12, color: "#666", marginBottom: 4 }}>Доступных ботов</div>
              <div style={{ fontSize: 16, fontWeight: 600, color: "#3b82f6" }}>
                {health.bots || 0}
              </div>
            </div>
            <div>
              <div style={{ fontSize: 12, color: "#666", marginBottom: 4 }}>Всего запусков</div>
              <div style={{ fontSize: 16, fontWeight: 600, color: "#8b5cf6" }}>
                {health.total_runs || 0}
              </div>
            </div>
          </div>
        </Card>
      )}

      {/* Доступные боты */}
      <Card title="Доступные боты" style={{ marginBottom: 24 }}>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 16 }}>
          {bots.map(bot => (
            <div
              key={bot.name}
              style={{
                border: "1px solid #ddd",
                borderRadius: 8,
                padding: 16,
                backgroundColor: "#f9f9f9",
              }}
            >
              <div style={{ marginBottom: 8 }}>
                <h3 style={{ fontSize: 16, fontWeight: 600, margin: 0, marginBottom: 4 }}>
                  {bot.display_name}
                </h3>
                <p style={{ fontSize: 13, color: "#666", margin: 0 }}>
                  {bot.description}
                </p>
              </div>
              <div style={{ fontSize: 12, color: "#999", marginBottom: 12 }}>
                Класс: <code>{bot.name}</code>
              </div>
              <Button
                onClick={() => {
                  setSelectedBot(bot);
                  setShowRunModal(true);
                  setRunParams({});
                }}
                disabled={runningBots[bot.name]}
                style={{ width: "100%" }}
              >
                {runningBots[bot.name] ? "Запускается..." : "Запустить сейчас"}
              </Button>
            </div>
          ))}
        </div>
      </Card>

      {/* Активные расписания */}
      <Card title="Расписание" style={{ marginBottom: 24 }}>
        {schedules.length > 0 ? (
          <DataTable
            columns={[
              { key: "bot_name", label: "Бот", width: "30%" },
              { key: "schedule_type", label: "Тип", width: "15%" },
              { key: "schedule_desc", label: "Расписание", width: "40%" },
              { key: "last_run", label: "Последний запуск", width: "15%" },
            ]}
            rows={schedules.map(sch => ({
              ...sch,
              schedule_desc:
                sch.interval_minutes
                  ? `каждые ${sch.interval_minutes} минут`
                  : sch.cron
                  ? sch.cron
                  : "По расписанию",
              last_run: sch.last_run_at
                ? new Date(sch.last_run_at).toLocaleString("ru-RU")
                : "Не запускался",
            }))}
            onRowClick={() => {}}
          />
        ) : (
          <p style={{ color: "#666" }}>Нет активных расписаний</p>
        )}
      </Card>

      {/* История запусков */}
      <Card title="История запусков (последние 20)" style={{ marginBottom: 24 }}>
        {tasks.length > 0 ? (
          <DataTable
            columns={[
              { key: "id", label: "ID", width: "15%" },
              { key: "bot_name", label: "Бот", width: "20%" },
              { key: "status", label: "Статус", width: "15%" },
              { key: "created_at", label: "Начало", width: "20%" },
              { key: "duration_ms", label: "Время", width: "10%" },
              { key: "result", label: "Результат", width: "20%" },
            ]}
            rows={tasks.map(task => ({
              ...task,
              created_at: new Date(task.created_at).toLocaleString("ru-RU"),
              duration_ms: task.duration_ms ? `${Math.round(task.duration_ms / 1000)}s` : "-",
              status_badge:
                task.status === "completed"
                  ? "✓ Готов"
                  : task.status === "running"
                  ? "▶ Выполняется"
                  : task.status === "failed"
                  ? "✗ Ошибка"
                  : task.status,
            }))}
            onRowClick={() => {}}
          />
        ) : (
          <p style={{ color: "#666" }}>История пуста</p>
        )}
      </Card>

      {/* Modal для запуска бота */}
      {showRunModal && selectedBot && (
        <Modal onClose={() => setShowRunModal(false)}>
          <div style={{ padding: 24 }}>
            <h2 style={{ fontSize: 20, fontWeight: 600, marginBottom: 16 }}>
              Запуск {selectedBot.display_name}
            </h2>
            <p style={{ color: "#666", marginBottom: 20 }}>
              {selectedBot.description}
            </p>

            {selectedBot.parameters && selectedBot.parameters.length > 0 && (
              <div style={{ marginBottom: 20 }}>
                <h3 style={{ fontSize: 14, fontWeight: 600, marginBottom: 12 }}>Параметры:</h3>
                {selectedBot.parameters.map(param => (
                  <div key={param.name} style={{ marginBottom: 12 }}>
                    <label style={{ fontSize: 13, fontWeight: 500, marginBottom: 4, display: "block" }}>
                      {param.name}
                    </label>
                    <input
                      type="text"
                      value={runParams[param.name] || ""}
                      onChange={e => setRunParams(prev => ({ ...prev, [param.name]: e.target.value }))}
                      placeholder={param.default}
                      style={{
                        width: "100%",
                        padding: "8px 12px",
                        border: "1px solid #ddd",
                        borderRadius: 4,
                        fontSize: 13,
                      }}
                    />
                  </div>
                ))}
              </div>
            )}

            <div style={{ display: "flex", gap: 12, justifyContent: "flex-end" }}>
              <Button onClick={() => setShowRunModal(false)} variant="ghost">
                Отмена
              </Button>
              <Button onClick={() => handleRunBot(selectedBot.name)} variant="primary">
                Запустить
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
