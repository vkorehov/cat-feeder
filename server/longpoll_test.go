package main

import (
	"net/http"
	"net/url"
	"os"
	"strings"
	"testing"
	"time"
)

// heldCheckIn: a check-in with wait= in the background; its answer and how long it took
func heldCheckIn(t *testing.T, base string, wait string) chan time.Duration {
	t.Helper()
	done := make(chan time.Duration, 1)
	t0 := time.Now()
	go func() {
		r, err := http.PostForm(base+"/v1/poll?id="+TestID+"&wait="+wait, url.Values{"main": {"0.1"}})
		if err == nil {
			r.Body.Close()
		}
		done <- time.Since(t0)
	}()
	return done
}

func TestHeldCheckinAnswersAtFeedNow(t *testing.T) {
	s := testServer(t)
	ans, _ := checkIn(t, s, url.Values{"main": {"0.1"}})
	if ans["wait"] != float64(HoldS) {
		t.Fatalf("wait %v, want %d", ans["wait"], HoldS)
	}
	done := heldCheckIn(t, s.URL, "5")
	select {
	case d := <-done:
		t.Fatalf("a quiet check-in answered after %v: not held", d)
	case <-time.After(300 * time.Millisecond):
	}
	mu.Lock()
	feedNow[TestID], askedAt[TestID] = true, time.Now()
	mu.Unlock()
	select {
	case d := <-done:
		if d > 2*time.Second {
			t.Fatalf("answered %v after the order", d)
		}
	case <-time.After(3 * time.Second):
		t.Fatal("Feed now did not end the hold")
	}
	// the order is still told: the held answer delivered it as any answer does
	ans, _ = checkIn(t, s, url.Values{"main": {"0.1"}})
	if _, ok := ans["order"]; !ok {
		t.Fatalf("no order in the answer after the hold: %v", ans)
	}
}

func TestHeldCheckinEndsAtItsWaitAndOnASettingChange(t *testing.T) {
	s := testServer(t)
	done := heldCheckIn(t, s.URL, "1")
	select {
	case d := <-done:
		if d < 900*time.Millisecond || d > 2*time.Second {
			t.Fatalf("wait=1 answered after %v", d)
		}
	case <-time.After(3 * time.Second):
		t.Fatal("wait=1 never answered")
	}
	done = heldCheckIn(t, s.URL, "5")
	time.Sleep(100 * time.Millisecond)
	mu.Lock()
	intervals[TestID] = Intervals{Checkin: 17}
	mu.Unlock()
	select {
	case d := <-done:
		if d > 2*time.Second {
			t.Fatalf("answered %v after the change", d)
		}
	case <-time.After(3 * time.Second):
		t.Fatal("a new interval did not end the hold")
	}
}

func TestCheckinWithoutWaitIsNotHeld(t *testing.T) {
	s := testServer(t)
	t0 := time.Now()
	checkIn(t, s, url.Values{"main": {"0.1"}})
	if d := time.Since(t0); d > 500*time.Millisecond {
		t.Fatalf("a check-in without wait= took %v", d)
	}
}

func TestNoOfferListKeepsABoardOnItsOwnBuild(t *testing.T) {
	s := testServer(t)
	if err := os.WriteFile(imageDir+"/bl616_main.bin", []byte("xx feeder-build main 9.9 xx"), 0o600); err != nil {
		t.Fatal(err)
	}
	ans, _ := checkIn(t, s, url.Values{"main": {"0.1"}})
	if ans["main"] != "9.9" {
		t.Fatalf("no offer without the list: %v", ans)
	}
	if err := os.WriteFile(noOfferFile, []byte("AAAAAAAAAAAA\n"+TestID+"\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	ans, _ = checkIn(t, s, url.Values{"main": {"0.1"}})
	if _, ok := ans["main"]; ok {
		t.Fatalf("offered to a listed board: %v", ans)
	}
	if !strings.Contains(TestID, "7C3E") {
		t.Fatal("test id changed")
	}
}
