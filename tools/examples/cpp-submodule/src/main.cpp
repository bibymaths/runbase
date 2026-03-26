/**
 * wordcount — simple text-analysis tool for AlgoCell.
 *
 * Reads a file and outputs line count, word count, and character count
 * as structured key-value text.
 *
 * Usage: wordcount <input_file>
 */
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

int main(int argc, char* argv[]) {
    if (argc < 2) {
        std::cerr << "Usage: wordcount <input_file>" << std::endl;
        return 1;
    }

    const std::string filepath(argv[1]);
    std::ifstream infile(filepath);
    if (!infile.is_open()) {
        std::cerr << "ERROR: cannot open file: " << filepath << std::endl;
        return 1;
    }

    long line_count = 0;
    long word_count = 0;
    long char_count = 0;
    std::string line;

    while (std::getline(infile, line)) {
        ++line_count;
        char_count += static_cast<long>(line.size()) + 1; // +1 for newline

        std::istringstream stream(line);
        std::string word;
        while (stream >> word) {
            ++word_count;
        }
    }

    std::cout << "line_count: " << line_count << std::endl;
    std::cout << "word_count: " << word_count << std::endl;
    std::cout << "char_count: " << char_count << std::endl;

    return 0;
}
