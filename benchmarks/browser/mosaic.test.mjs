import assert from "node:assert/strict";
import test from "node:test";
import { Selection } from "@uwdata/mosaic-core";
import { eq } from "@uwdata/mosaic-sql";

test("crossfilter retains the originating view and filters the linked view", () => {
  const chart = {};
  const table = {};
  const selection = Selection.crossfilter();
  const predicate = eq("region", 2);
  selection.update({ source: chart, clients: new Set([chart]), value: 2, predicate });

  assert.equal(selection.predicate(chart), undefined);
  assert.deepEqual(selection.predicate(table), [predicate]);
  selection.reset();
  assert.deepEqual(selection.predicate(table), []);
});
