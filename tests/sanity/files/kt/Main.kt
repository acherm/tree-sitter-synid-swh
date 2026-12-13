package demo

data class User(val id: Int, val name: String)

fun main() {
    val user = User(1, "Ada")
    println("Hello ${user.name}")
}
