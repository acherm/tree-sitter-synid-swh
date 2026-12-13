package demo

case class User(id: Int, name: String)

object Main {
  def main(args: Array[String]): Unit = {
    val user = User(1, "Ada")
    println(s"Hello ${user.name}")
  }
}
