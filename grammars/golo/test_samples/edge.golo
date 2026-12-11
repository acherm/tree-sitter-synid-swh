#!/usr/bin/env golosh
module edge.Cases

import java.lang.Thread

let answer = 42
----
Doc right after a module-level let.
With a `----` inside a line, and --- dashes.
----
function π = |α, β| -> α + β

var counter = 0
@checkArguments(isInteger(): andThen(isPositive()), isString())
function deco = |n, s| {
  let t = Thread({
    println("in thread # not a comment")
  })
  promise: then(|v| -> v): catch(|e| -> null): in(1): with(2): is(3)
  let adder = |a| -> |b| -> a + b
  println(adder(1)(2))
  let conf = map[
    ["extends", "java.lang.Object"],  # trailing comment
    ["implements", map[
      ["run", |this| { }]
    ]]
  ]
  let o = DynamicObject():
    name("x"):
    define("f", |this| -> this: name())
  let v = o?: name() orIfNull "n/a"
  let neg = [-1, - 2, 3 - -4, -1.5e-3, -7_L]
  if (a < b) and (not c) or d oftype java.lang.String.class { }
  return (-> 1)()
}

function empty = { }
function one = -> 1
function vr = |args...| -> args: length()
