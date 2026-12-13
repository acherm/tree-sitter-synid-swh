#include <vector>
#include <iostream>

namespace demo {

template <typename T>
class Stack {
public:
    void push(const T& v) { items_.push_back(v); }
    std::size_t size() const { return items_.size(); }
private:
    std::vector<T> items_;
};

}  // namespace demo

int main() {
    demo::Stack<int> s;
    s.push(1);
    std::cout << s.size() << std::endl;
    return 0;
}
