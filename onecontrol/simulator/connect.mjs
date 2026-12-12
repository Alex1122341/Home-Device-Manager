import {household} from './home.mjs';

// Virtual ownership challenge. Only fixture identities are addressable.
export function connect({id, confirmed, networkIdentity, pairingIdentity, code, interrupt}) {
  const endpoint = household().find(item => item.id === id);
  const trace = ['not-networked'];
  function end(status) {
    return {simulation:true,status,trace:[...trace,status],paired:status==='authorized'};
  }
  if (!endpoint || endpoint.discover().status !== 'discovered' ||
      endpoint.identify().status !== 'identified') return end('unsupported');
  if (confirmed !== endpoint.id) return end('wrong-target');
  trace.push('confirmed');
  if (endpoint.join(code).status !== 'joined') return end('wrong-credentials');
  trace.push('provisioned');
  // Discard this isolated session on any failure. Never return a live endpoint on failure.
  function abort(status) {
    endpoint.cancel();
    return {...end(status),online:endpoint.state.online};
  }
  if (interrupt) return abort(interrupt === 'timeout' ? 'timeout' : 'cancelled');
  if (!endpoint.state.online || networkIdentity !== endpoint.id) return abort('wrong-network-identity');
  trace.push('network-verified');
  if (pairingIdentity !== endpoint.id) return abort('wrong-pairing-identity');
  if (endpoint.pair(code).status !== 'paired') return abort('pairing-failed');
  trace.push('paired');
  const capability = endpoint.state.capabilities[0].name;
  if (endpoint.authorize('owner',capability,'get').status !== 'authorized') return end('denied');
  return {...end('authorized'),endpoint};
}
