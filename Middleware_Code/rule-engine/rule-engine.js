// rule-engine.js - MongoDB 版
const express = require('express');
const axios = require('axios');
const mongoose = require('mongoose');
const app = express();

app.use(express.json());

const POLL_INTERVAL = 10000;
const AGGREGATOR_URL = 'http://aggregator.default/all-status';
const DISPATCHER_URL = 'http://dispatcher.default/dispatch';

// MongoDB Rule Schema
const ruleSchema = new mongoose.Schema({
  id: { type: String, required: true, unique: true },
  trigger: {
    sensor: String,
    operator: String,
    value: mongoose.Schema.Types.Mixed
  },
  action: {
    deviceId: String,
    action: String,
    parameters: Object
  },
  active: Boolean
});

const Rule = mongoose.model('Rule', ruleSchema);

function normalizeOperator(operator) {
  if (!operator) return '';
  const op = String(operator).trim().toLowerCase();
  if (op === 'before') return '<';
  if (op === 'after') return '>';
  if (op === 'at') return '==';
  if (op === 'between') return 'between';
  return operator;
}

function getOperatorFamily(operator) {
  const normalized = normalizeOperator(operator);
  if (normalized === '>' || normalized === '>=') return 'gt';
  if (normalized === '<' || normalized === '<=') return 'lt';
  if (normalized === '==' || normalized === '!=') return 'eq';
  if (normalized === 'between') return 'between';
  return 'unknown';
}

function sameRuleType(a, b) {
  return (
    (a.trigger && a.trigger.sensor) === (b.trigger && b.trigger.sensor) &&
    (a.action && a.action.deviceId) === (b.action && b.action.deviceId) &&
    (a.action && a.action.action) === (b.action && b.action.action) &&
    getOperatorFamily((a.trigger && a.trigger.operator)) === getOperatorFamily((b.trigger && b.trigger.operator))
  );
}


const MINUTES_PER_DAY = 24 * 60;
const TIME_AT_TOLERANCE_MINUTES = 1;

function isTimeSensor(sensor) {
  return ['timeOfDay', 'clock', 'time'].includes(String(sensor || ''));
}

function parseTimeToMinutes(value) {
  if (value === null || value === undefined) return null;
  if (typeof value === 'number' && Number.isFinite(value)) return value;

  const raw = String(value).trim();
  if (!raw) return null;

  const lower = raw.toLowerCase();
  let hour;
  let minute = 0;

  let match = lower.match(/(\d{1,2})\s*[:：.]\s*(\d{1,2})/);
  if (match) {
    hour = Number(match[1]);
    minute = Number(match[2]);
  } else {
    match = lower.match(/(\d{1,2})\s*(?:点|时)\s*(?:(\d{1,2})\s*分?)?/);
    if (match) {
      hour = Number(match[1]);
      minute = match[2] === undefined ? 0 : Number(match[2]);
    } else if (lower.includes('noon') || lower.includes('中午')) {
      hour = 12;
    } else if (lower.includes('midnight') || lower.includes('午夜') || lower.includes('凌晨')) {
      hour = 0;
    } else {
      return null;
    }
  }

  const isPm = /\bpm\b/.test(lower) || lower.includes('下午') || lower.includes('晚上') || lower.includes('傍晚');
  const isAm = /\bam\b/.test(lower) || lower.includes('上午') || lower.includes('早上') || lower.includes('凌晨');
  if (isPm && hour < 12) hour += 12;
  if (isAm && hour === 12) hour = 0;

  if (!Number.isFinite(hour) || !Number.isFinite(minute)) return null;
  if (hour < 0 || hour > 23 || minute < 0 || minute > 59) return null;
  return hour * 60 + minute;
}

function valuePart(value, keys) {
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    for (const key of keys) {
      if (value[key] !== undefined) return value[key];
    }
  }
  return value;
}

function timeRangeFromTrigger(trigger) {
  const op = normalizeOperator((trigger && trigger.operator));
  const value = (trigger && trigger.value);
  let start;
  let end;

  if (op === 'between') {
    if (typeof value === 'string') {
      const parts = value.split(/\s*(?:-|~|to||)\s*/i);
      start = parseTimeToMinutes(parts[0]);
      end = parseTimeToMinutes(parts[1]);
    } else {
      start = parseTimeToMinutes(valuePart(value, ['start', 'from', 'begin']));
      end = parseTimeToMinutes(valuePart(value, ['end', 'to', 'until', 'before']));
    }
  } else if (op === '<' || op === '<=') {
    start = 0;
    end = parseTimeToMinutes(valuePart(value, ['end', 'before', 'until', 'at']));
  } else if (op === '>' || op === '>=') {
    start = parseTimeToMinutes(valuePart(value, ['start', 'after', 'from', 'at']));
    end = MINUTES_PER_DAY - 1;
  } else if (op === '==') {
    const at = parseTimeToMinutes(valuePart(value, ['at', 'time']));
    if (at === null) return null;
    start = Math.max(0, at - TIME_AT_TOLERANCE_MINUTES);
    end = Math.min(MINUTES_PER_DAY - 1, at + TIME_AT_TOLERANCE_MINUTES);
  } else {
    return null;
  }

  if (start === null || end === null) return null;
  return { min: start, max: end, type: 'time' };
}

function splitTimeRange(range) {
  if (!range || range.type !== 'time') return [range];
  if (range.min <= range.max) return [{ min: range.min, max: range.max }];
  return [
    { min: range.min, max: MINUTES_PER_DAY - 1 },
    { min: 0, max: range.max }
  ];
}

function isMinuteInTimeRange(minute, range) {
  if (!range) return false;
  return splitTimeRange(range).some(part => minute >= part.min && minute <= part.max);
}

function localDateString(now) {
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function isTimeRuleActiveToday(value, now) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return true;
  if (value.repeat === 'once' && value.date) {
    return value.date === localDateString(now);
  }
  if (Array.isArray(value.days) && value.days.length > 0) {
    const day = now.getDay();
    const names = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];
    return value.days.some(d => String(d).toLowerCase() === names[day] || Number(d) === day);
  }
  return true;
}

function isTimeTriggered(trigger, now = new Date()) {
  if (!isTimeRuleActiveToday((trigger && trigger.value), now)) return false;
  const range = timeRangeFromTrigger(trigger);
  if (!range) return false;
  const currentMinute = now.getHours() * 60 + now.getMinutes();
  return isMinuteInTimeRange(currentMinute, range);
}

function getConditionRange(rule) {
  if (isTimeSensor((rule.trigger && rule.trigger.sensor))) {
    return timeRangeFromTrigger(rule.trigger);
  }

  const op = normalizeOperator((rule.trigger && rule.trigger.operator));
  const v = Number((rule.trigger && rule.trigger.value));
  if (!Number.isFinite(v)) return null;

  switch (op) {
    case '>':
      return { min: v, minInclusive: false, max: Infinity, maxInclusive: false };
    case '>=':
      return { min: v, minInclusive: true, max: Infinity, maxInclusive: false };
    case '<':
      return { min: -Infinity, minInclusive: false, max: v, maxInclusive: false };
    case '<=':
      return { min: -Infinity, minInclusive: false, max: v, maxInclusive: true };
    case '==':
      return { min: v, minInclusive: true, max: v, maxInclusive: true };
    case '!=':
      return { notEqual: v };
    default:
      return null;
  }
}

function rangesOverlap(a, b) {
  if (!a || !b) return false;

  if (a.type === 'time' || b.type === 'time') {
    if (a.type !== 'time' || b.type !== 'time') return false;
    return splitTimeRange(a).some(left => splitTimeRange(b).some(right => rangesOverlap(left, right)));
  }

  if (Object.prototype.hasOwnProperty.call(a, 'notEqual') || Object.prototype.hasOwnProperty.call(b, 'notEqual')) {
    if (a.notEqual !== undefined && b.notEqual !== undefined) return true;

    const ne = a.notEqual !== undefined ? a.notEqual : b.notEqual;
    const other = a.notEqual !== undefined ? b : a;

    if (!other) return false;

    if (other.min !== undefined && other.max !== undefined) {
      const aboveMin = other.min === -Infinity || ne > other.min || (ne === other.min && other.minInclusive);
      const belowMax = other.max === Infinity || ne < other.max || (ne === other.max && other.maxInclusive);

      if (other.min === other.max && other.minInclusive && other.maxInclusive && aboveMin && belowMax) {
        return false;
      }
      return true;
    }

    return true;
  }

  const left = Math.max(a.min, b.min);
  const right = Math.min(a.max, b.max);

  if (left < right) return true;
  if (left > right) return false;

  const aIncludes = (left === a.min ? a.minInclusive : a.maxInclusive);
  const bIncludes = (left === b.min ? b.minInclusive : b.maxInclusive);

  return aIncludes && bIncludes;
}

function isConflictingRule(existingRule, incomingRule) {
  const sameTarget = (
    (existingRule.trigger && existingRule.trigger.sensor) === (incomingRule.trigger && incomingRule.trigger.sensor) &&
    (existingRule.action && existingRule.action.deviceId) === (incomingRule.action && incomingRule.action.deviceId)
  );

  if (!sameTarget) return false;

  if ((existingRule.action && existingRule.action.action) === (incomingRule.action && incomingRule.action.action)) {
    return false;
  }

  return rangesOverlap(getConditionRange(existingRule), getConditionRange(incomingRule));
}

// 判断是否触发
function isTriggered(trigger, currentState) {
    let sensorValue = null;
    const sensor = trigger.sensor;

    if (isTimeSensor(sensor)) {
      return isTimeTriggered(trigger, new Date());
    }
  
    if (currentState[sensor] && typeof currentState[sensor] === 'object') {
      // 自动尝试从嵌套结构中提取单一数值
      const values = Object.values(currentState[sensor]);
      const firstNumeric = values.find(v => typeof v === 'number');
      sensorValue = firstNumeric;
    } else {
      sensorValue = currentState[sensor];
    }
  
    if (sensorValue == null || typeof sensorValue !== 'number') return false;
  
    switch (normalizeOperator(trigger.operator)) {
      case '>': return sensorValue > trigger.value;
      case '>=': return sensorValue >= trigger.value;
      case '<': return sensorValue < trigger.value;
      case '<=': return sensorValue <= trigger.value;
      case '==': return sensorValue === trigger.value;
      case '!=': return sensorValue !== trigger.value;
      default: return false;
    }
}

// 🧠 定时检查规则
async function checkRulesAndExecute() {
  try {
    console.log("🔄 Calling aggregator status...");
    const aggResp = await axios.get(AGGREGATOR_URL);
    const currentState = aggResp.data;

    const rules = await Rule.find({ active: true });
    for (const rule of rules) {
      if (isTriggered(rule.trigger, currentState)) {
        console.log(`✅ Rule Triggered：${rule.id}`);
        const dispatchResp = await axios.post(DISPATCHER_URL, rule.action);
        console.log(`🚀 Executed Scucessfully:`, dispatchResp.data);
      } else {
        console.log(`⏸️ Rule is not met：${rule.id}`);
      }
    }
  } catch (err) {
    console.error("❌ Rule failed to execute:", err.message);
  }
}

// API: 获取所有规则
app.get('/rules', async (req, res) => {
  const rules = await Rule.find();
  res.json(rules);
});

// API: 添加新规则
app.post('/rules', async (req, res) => {
  try {
    const newRule = req.body;
    console.log("===== POST /rules =====");
    console.log("Received newRule:", JSON.stringify(newRule, null, 2));

    if (!newRule.id || !newRule.trigger || !newRule.action) {
      return res.status(400).json({ error: "Lose necessary field（id, trigger, action）" });
    }

    const validOperators = ['>', '<', '>=', '<=', '==', '!=', 'before', 'after', 'between', 'at'];
    if (!validOperators.includes(newRule.trigger.operator)) {
      return res.status(400).json({ error: `Do not support：${newRule.trigger.operator}` });
    }

    const sameId = await Rule.findOne({ id: newRule.id });
    if (sameId) {
      return res.status(400).json({ error: `Rule ID '${newRule.id}' is exist.` });
    }

    const allRules = await Rule.find({});

    // 1) 同类型规则：直接更新，不新增
    const sameTypeRule = allRules.find(rule => sameRuleType(rule, newRule));
    if (sameTypeRule) {
      sameTypeRule.trigger = newRule.trigger;
      sameTypeRule.action = newRule.action;
      sameTypeRule.active = (newRule.active !== undefined ? newRule.active : true);
      await sameTypeRule.save();

      console.log("♻️ Existing rule updated:", sameTypeRule);

      return res.status(201).json({
        message: "Rule updated successfully",
        operation: "updated",
        rule: sameTypeRule
      });
    }

    // 2) 冲突规则：删掉旧的，再创建新的
    const conflictRules = allRules.filter(rule => isConflictingRule(rule, newRule));
    if (conflictRules.length > 0) {
      const deletedIds = conflictRules.map(rule => rule.id);
      await Rule.deleteMany({ id: { $in: deletedIds } });

      const createdRule = new Rule({
        ...newRule,
        active: (newRule.active !== undefined ? newRule.active : true)
      });
      await createdRule.save();

      console.log("⚠️ Conflicting old rules deleted:", deletedIds);
      console.log("✅ New replacement rule saved:", createdRule);

      return res.status(201).json({
        message: "Conflicting old rules deleted, new rule created",
        operation: "replaced_conflicts",
        deletedRuleIds: deletedIds,
        rule: createdRule
      });
    }

    // 3) 既不是同类型更新，也没有冲突：正常创建
    const createdRule = new Rule({
      ...newRule,
      active: (newRule.active !== undefined ? newRule.active : true)
    });
    await createdRule.save();

    console.log("✅ Rule saved to MongoDB:", createdRule);

    return res.status(201).json({
      message: "Rule has been added!",
      operation: "created",
      rule: createdRule
    });

  } catch (err) {
    console.error("❌ Error while saving rule:", err);
    return res.status(500).json({ error: err.message });
  }
});

// API: 删除规则
app.delete('/rules/:id', async (req, res) => {
  const ruleId = req.params.id;
  const result = await Rule.findOneAndDelete({ id: ruleId });
  if (!result) {
    return res.status(404).json({ error: `Rule '${ruleId}' Not Exist` });
  }
  res.json({ message: `Rule '${ruleId}' Deleted Successfully` });
});

// ✅ 启动服务
async function startServer() {
  try {
    const mongoUri = process.env.MONGODB_URI || 'mongodb://mongo:27017/ruleengine';
    console.log("⏳ Connecting MongoDB...");
    await mongoose.connect(mongoUri, { useNewUrlParser: true, useUnifiedTopology: true });
    console.log("✅ MongoDB is connected");

    setInterval(checkRulesAndExecute, POLL_INTERVAL);
    console.log("🧠 Automated Rule Starting...");

    const port = process.env.PORT || 3000;
    app.listen(port, () => {
      console.log(`📡 Rule Engine serving is listening to ${port}`);
    });
  } catch (err) {
    console.error("❌ MongoDB can't be connected:", err);
  }
}

startServer();
