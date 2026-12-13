import Foundation

struct Point {
    var x: Double
    var y: Double

    func norm() -> Double {
        return (x * x + y * y).squareRoot()
    }
}

print(Point(x: 3, y: 4).norm())
