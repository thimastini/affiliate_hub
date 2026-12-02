import { describe, expect, it } from "vitest";
import { describeSchedule, fromCron, toCron } from "./schedule";

const ALL = [0, 1, 2, 3, 4, 5, 6];

describe("fromCron", () => {
  it("reads a daily time", () => {
    expect(fromCron("0 6 * * *")).toEqual({ kind: "daily", time: "06:00", days: ALL });
    expect(fromCron("30 4 * * *")).toEqual({ kind: "daily", time: "04:30", days: ALL });
  });
  it("reads weekdays as ranges, lists and 7 = Sunday", () => {
    expect(fromCron("0 9 * * 1-5")).toEqual({ kind: "daily", time: "09:00", days: [1, 2, 3, 4, 5] });
    expect(fromCron("0 9 * * 1,3,5")).toEqual({ kind: "daily", time: "09:00", days: [1, 3, 5] });
    expect(fromCron("0 9 * * 6,7")).toEqual({ kind: "daily", time: "09:00", days: [0, 6] });
  });
  it("reads every N minutes and every N hours", () => {
    expect(fromCron("*/5 * * * *")).toEqual({ kind: "minutes", every: 5, days: ALL });
    expect(fromCron("0 */2 * * 1-5")).toEqual({ kind: "hours", every: 2, minute: 0, days: [1, 2, 3, 4, 5] });
    expect(fromCron("15 * * * *")).toEqual({ kind: "hours", every: 1, minute: 15, days: ALL });
  });
  it("keeps anything else as raw cron", () => {
    for (const cron of ["0 9 1 * *", "*/7 * * * *", "0 6,18 * * *", "bad", "0 25 * * *"]) {
      expect(fromCron(cron)).toEqual({ kind: "custom", cron });
    }
  });
});

describe("toCron", () => {
  it("round-trips what it reads", () => {
    for (const cron of ["0 6 * * *", "30 4 * * *", "0 9 * * 1-5", "0 9 * * 1,3,5", "*/5 * * * *", "0 */2 * * 1-5", "15 * * * *"]) {
      expect(toCron(fromCron(cron))).toBe(cron);
    }
  });
  it("writes Sunday as 0 and short runs as a list", () => {
    expect(toCron({ kind: "daily", time: "09:00", days: [0, 6] })).toBe("0 9 * * 0,6");
    expect(toCron({ kind: "daily", time: "09:00", days: [5, 6] })).toBe("0 9 * * 5,6");
  });
});

describe("describeSchedule", () => {
  it("says it the way a person would", () => {
    expect(describeSchedule(fromCron("0 6 * * *"))).toBe("Todo dia às 06:00");
    expect(describeSchedule(fromCron("0 9 * * 1-5"))).toBe("Dias úteis às 09:00");
    expect(describeSchedule(fromCron("0 9 * * 0,6"))).toBe("Fins de semana às 09:00");
    expect(describeSchedule(fromCron("0 9 * * 1,3,5"))).toBe("Seg, qua e sex às 09:00");
    expect(describeSchedule(fromCron("*/5 * * * *"))).toBe("A cada 5 minutos");
    expect(describeSchedule(fromCron("0 */2 * * 1-5"))).toBe("A cada 2 horas, dias úteis");
    expect(describeSchedule(fromCron("15 * * * *"))).toBe("A cada hora, no minuto 15");
    expect(describeSchedule(fromCron("0 9 1 * *"))).toBe("Cron: 0 9 1 * *");
  });
});
