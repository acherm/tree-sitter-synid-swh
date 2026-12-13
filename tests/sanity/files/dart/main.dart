class Point {
  final double x;
  final double y;
  const Point(this.x, this.y);
}

void main() {
  final p = Point(3, 4);
  print('${p.x}, ${p.y}');
}
