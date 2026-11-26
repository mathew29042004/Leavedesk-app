import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { makeRequest, signIn } from '../../../testing/data';
import { LeaveStore } from './leave-store';

describe('LeaveStore', () => {
  let store: LeaveStore;
  let server: HttpTestingController;

  beforeEach(() => {
    signIn();
    TestBed.configureTestingModule({
      providers: [LeaveStore, provideHttpClient(), provideHttpClientTesting()],
    });
    store = TestBed.inject(LeaveStore);
    server = TestBed.inject(HttpTestingController);
  });

  function expectList() {
    return server.expectOne((call) => call.url === '/api/leave-requests');
  }

  it('loads requests and adds up the days left', () => {
    store.load();
    expect(store.state()).toBe('loading');
    server.expectOne('/api/employees/3/balance').flush([{ remaining: 18.5 }, { remaining: 10 }]);
    expectList().flush({ items: [makeRequest(1)], next_cursor: null });
    expect(store.totalDaysLeft()).toBe(28.5);
    expect(store.requests().length).toBe(1);
    expect(store.state()).toBe('success');
  });

  it('has an error state', () => {
    store.loadRequests();
    expectList().flush(null, { status: 500, statusText: 'Error' });
    expect(store.state()).toBe('error');
  });

  it('goes to the next page and back', () => {
    store.loadRequests();
    expectList().flush({ items: [makeRequest(1)], next_cursor: 'page2' });
    store.nextPage();
    const second = expectList();
    expect(second.request.params.get('cursor')).toBe('page2');
    second.flush({ items: [makeRequest(2)], next_cursor: null });
    expect(store.hasNext()).toBe(false);
    store.previousPage();
    expect(expectList().request.params.has('cursor')).toBe(false);
  });

  it('starts at the first page when the filter changes', () => {
    store.loadRequests();
    expectList().flush({ items: [], next_cursor: 'page2' });
    store.nextPage();
    expectList().flush({ items: [], next_cursor: null });
    store.setStatus('PENDING');
    const call = expectList();
    expect(call.request.params.get('status')).toBe('PENDING');
    expect(call.request.params.has('cursor')).toBe(false);
    expect(store.hasPrevious()).toBe(false);
  });
});
