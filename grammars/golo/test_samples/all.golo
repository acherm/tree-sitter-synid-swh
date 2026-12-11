----
Module doc
----
@Deprecated
module my.test.Module

import java.util.{List, Map,
  Set}
import .relative.Mod
import gololang.Errors

let CONST = 42
var state = list[]

----
doc
----
@!memo
@deco(1, "a")
local function f = |a, b...| {
  let x = 1_000
  var y = -3
  let z = 10_L + 3_B * 1.5 / 2.0e-3 % 1.5_F - 1e10_B + 1_F
  let c = 'a'
  let d = '\n'
  let e = 'é'
  let s = "str \" \\ \t A"
  let m = """multi "quoted" ""
   \""" lines"""
  let k = java.util.List.class
  let kk = my.Mod.module
  let r = ^f
  let r2 = ^my.mod::f\2
  let r3 = ^g\3...
  y = x - 1
  y = x -1
  let a1, b1 = [1, 2]
  var h, t... = list[1, 2, 3]
  h, t = foo()
  let n = null orIfNull true and false or not x is y
  let o = a isnt b and a oftype String.class
  let p = a == b or a != b or a < b or a <= b or a > b or a >= b
  let rng = [1..10]
  let comp = list[x * 2 foreach x in rng when x % 2 == 0]
  let comp2 = set[ [x, y] foreach x in [1..3] foreach y in [1..3] ]
  let comp3 = array[i for (var i = 0, i < 3, i = i + 1)]
  let coll = [array[1], list[], set[1,2], map[[1, 2], ["a", 'b']], vector[1], tuple[1, 2]]
  let fn = |x| -> x + 1
  let fn2 = -> 42
  let fn3 = { return 1 }
  let fn4 = |a, b| { return a + b }
  fn(1)(2)(3)
  foo: bar(): baz()?: qux(1, 2)
  a.b.c(1)!(2)
  f!(1)
  (|x| -> x)(1)
  "abc": length()
  foo(a = 1, b = 2)
  let w = a + b with {
    a = 1
    b, c = [1, 2]
  }
  let res = match {
    when x == 1 then "one"
    when x == 2
      then "two"
    otherwise "many"
  }
  case {
    when x == 1 { println("1") }
    when x == 2 {
    }
    otherwise { }
  }
  if x { return } else if y { return 1 } else { throw IllegalStateException("x") }
  while true { break }
  for (var i = 0, i < 10, i = i + 1) { continue }
  foreach x in xs { }
  foreach (x in xs) { }
  foreach a, b in xs when a > b { }
  foreach (a, b... in xs when a > b) { }
  try { } catch (e) { } finally { }
  try { } finally { }
  try { } catch (e) { }
  let `is = 3
  println(`is)
  return x
    + 1
}

struct Point = { x, y }
struct P3 = {
  ----
  the x
  ----
  x,
  _private
}

union Option = {
  Some = { value }
  None
}

union Tree = {
  ----
  doc
  ----
  Node = { left, right }
  Leaf = { value }
  Empty
}

augmentation Foo = {
  function bar = |this| -> 1
  @deco
  function baz = |this| { }
}

augment java.lang.String {
  ----
  d
  ----
  function yo = |this| -> "yo " + this
}
pimp java.util.List with Foo, other.Mod.Bar
augment Point with Foo

macro myMacro = |a| -> a

&use("x")
&ns.mac {
  function inner = -> 1
}
&block { println("a") }
@(deco: with(1))
function last = -> &mac(1) + &other
function main = |args| { println(args) }
