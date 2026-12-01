#
# Age-Transparent Freshness in NDN-Based IoT Networks: top-level makefile.
#
# Requires OMNeT++ 6.4 on the path (source <omnetpp>/setenv) and INET 4.6
# built in ../inet4.6, or INET_PROJ set to wherever it is:
#
#   make makefiles
#   make MODE=release -j$(nproc)
#
INET_PROJ ?= $(realpath ../inet4.6)

.PHONY: all makefiles checkmakefiles clean cleanall

# Two phases: generate every _m.h/_m.cc first, then compile. One phase with
# -j lets two parallel opp_msgtool runs reach the same .msg through different
# relative paths and race on the output.
all: checkmakefiles
	@cd src && $(MAKE) msgheaders && $(MAKE)

makefiles:
	@cd src && opp_makemake -f --deep -O out -o ndniot -I. \
	  -KINET_PROJ=$(INET_PROJ) -DINET_IMPORT \
	  -I'$$(INET_PROJ)/src' -L'$$(INET_PROJ)/src' -lINET'$$(D)'

checkmakefiles:
	@if [ ! -f src/Makefile ]; then \
	    echo; echo '====================================================='; \
	    echo 'src/Makefile does not exist. Run "make makefiles" first.'; \
	    echo '====================================================='; echo; exit 1; \
	fi

clean: checkmakefiles
	@cd src && $(MAKE) clean

cleanall: checkmakefiles
	@cd src && $(MAKE) MODE=release clean
	@cd src && $(MAKE) MODE=debug clean
	@rm -f src/Makefile
