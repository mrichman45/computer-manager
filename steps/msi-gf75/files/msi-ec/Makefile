# Builds msi-ec for the kernel KVER. CachyOS builds its kernels with Clang; a module must use the same compiler.
KVER ?= $(shell uname -r)
KDIR ?= /lib/modules/$(KVER)/build
CLANG := $(shell grep -qs '^CONFIG_CC_IS_CLANG=y' $(KDIR)/include/config/auto.conf && echo LLVM=1)

obj-m := msi-ec.o
ccflags-y := -std=gnu11 -Wno-declaration-after-statement

all:
	$(MAKE) $(CLANG) -C $(KDIR) M=$(CURDIR) modules
clean:
	$(MAKE) $(CLANG) -C $(KDIR) M=$(CURDIR) clean
