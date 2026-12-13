CC = cc
CFLAGS = -Wall

all: demo

demo: main.o util.o
	$(CC) $(CFLAGS) -o $@ $^

clean:
	rm -f demo *.o

.PHONY: all clean
