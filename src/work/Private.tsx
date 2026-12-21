import { useEffect, useRef, useState } from 'react'
import {
  BrowserProvider,
  Contract,
  AbiCoder,
  keccak256,
  type Eip1193Provider,
} from 'ethers'
import { api, Card, Field, form, useAction, useData } from './shared'
import type { Integration, User } from './types'
const abi = [
  'function providerId(address) view returns(uint8)',
  'function termsBinding(address) view returns(bytes32)',
  'function roundId() view returns(bytes32)',
  'function closed() view returns(bool)',
  'function cancelled() view returns(bool)',
  'function expiresAt() view returns(uint64)',
  'function viewer() view returns(address)',
  'function output(bytes32) view returns(bytes32,bytes32)',
  'function submit(bytes32,bytes32,bytes32,bytes)',
  'function cancel(bytes32)',
]
export default function Private({ user }: { user: User }) {
  const config = useData<Integration>('/integrations'),
    history = useData<{ tx: string; chain: number }[]>('/blockchain/history'),
    action = useAction()
  const [address, setAddress] = useState(''),
    [status, setStatus] = useState(''),
    [result, setResult] = useState(''),
    [receipt, setReceipt] = useState('')
  const walletVersion = useRef(0)
  useEffect(() => {
    const wallet = (
      window as Window & {
        ethereum?: {
          on?: (name: string, fn: () => void) => void
          removeListener?: (name: string, fn: () => void) => void
        }
      }
    ).ethereum
    const clear = () => {
      walletVersion.current++
      setAddress('')
      setStatus('')
      setResult('')
      setReceipt('')
    }
    const events = ['accountsChanged', 'chainChanged', 'disconnect']
    events.forEach((name) => wallet?.on?.(name, clear))
    return () => {
      walletVersion.current++
      events.forEach((name) => wallet?.removeListener?.(name, clear))
    }
  }, [])
  async function connect() {
    if (!config.data?.contract)
      throw Error('A verified Sepolia contract address is required.')
    const injected = (window as Window & { ethereum?: Eip1193Provider })
      .ethereum
    if (!injected)
      throw Error(
        'Open an Ethereum wallet browser or install an EIP-1193 wallet.',
      )
    const provider = new BrowserProvider(injected)
    await provider.send('eth_requestAccounts', [])
    if ((await provider.getNetwork()).chainId !== 11155111n)
      throw Error('Select Ethereum Sepolia in your wallet.')
    const signer = await provider.getSigner(),
      who = await signer.getAddress()
    if ((await provider.getCode(config.data.contract)) === '0x')
      throw Error('No deployed contract at this address.')
    const contract = new Contract(config.data.contract, abi, signer)
    const round = await contract.roundId()
    setAddress(who)
    setStatus(
      (await contract.cancelled())
        ? 'Cancelled'
        : (await contract.closed())
          ? 'Closed'
          : 'Accepting submissions',
    )
    return { provider, signer, who, contract, round }
  }
  async function clientFor(
    provider: BrowserProvider,
    signer: Awaited<ReturnType<BrowserProvider['getSigner']>>,
  ) {
    const [
      { createCofheConfig, createCofheClient },
      { Ethers6Adapter },
      { sepolia },
    ] = await Promise.all([
      import('@cofhe/sdk/web'),
      import('@cofhe/sdk/adapters'),
      import('@cofhe/sdk/chains'),
    ])
    const client = createCofheClient(
      createCofheConfig({ supportedChains: [sepolia], useWorkers: false }),
    )
    const clients = await Ethers6Adapter(provider, signer)
    await client.connect(clients.publicClient, clients.walletClient)
    return client
  }
  async function remember(tx: { hash: string; wait: () => Promise<unknown> }) {
    await tx.wait()
    setReceipt(tx.hash)
    await api('/blockchain/history', 'POST', { tx: tx.hash })
  }
  return (
    <Card title="Private blockchain comparison">
      <p>
        Ethereum Sepolia · synthetic eligible prices only. The provider enters
        paise in its own wallet session. The authorised viewer can read the
        selected ID and amount.
      </p>
      <div className="record">
        <strong>
          {config.data?.contract
            ? 'Configured deployment'
            : 'Deployment required'}
        </strong>
        <p>{config.data?.contract || 'No testnet address configured.'}</p>
        {address && (
          <p>
            {address.slice(0, 8)}…{address.slice(-6)} · {status}
          </p>
        )}
      </div>
      <button
        disabled={!config.data?.contract || action.busy}
        className="outline"
        onClick={() => void action.run(connect)}
      >
        Connect wallet and inspect round
      </button>
      {address && user.role === 'provider' && (
        <form
          className="work-form two-cols"
          onSubmit={(e) => {
            const f = form(e)
            setResult('')
            void action.run(async () => {
              const { provider, signer, who, contract, round } = await connect()
              if (!(await contract.providerId(who)))
                throw Error(
                  'This provider wallet is not registered in the round.',
                )
              const days = (date: string) =>
                Math.floor(new Date(date + 'T00:00:00Z').getTime() / 86400000)
              const binding = keccak256(
                AbiCoder.defaultAbiCoder().encode(
                  ['bytes32', 'address', 'tuple(uint32,uint32,uint32)'],
                  [round, who, [BigInt(f.pence), days(f.eta), days(f.expiry)]],
                ),
              )
              if (binding !== (await contract.termsBinding(who)))
                throw Error(
                  'Public offer terms differ from the registered round.',
                )
              const paise = BigInt(f.paise)
              if (paise <= 0n || paise >= 1n << 64n)
                throw Error('Enter positive uint64 paise.')
              const client = await clientFor(provider, signer),
                { Encryptable } = await import('@cofhe/sdk')
              const [handle, proof] = await client
                .encryptInputs([Encryptable.uint64(paise)])
                .setConsumingContract(config.data!.contract as `0x${string}`)
                .execute()
              await remember(
                await contract.submit(round, binding, handle, proof),
              )
              setStatus('Submission confirmed')
            })
          }}
        >
          <Field label="Private debit in paise" name="paise" type="number" />
          <Field
            label="Registered net credit in pence"
            name="pence"
            type="number"
          />
          <Field label="Expected receipt" name="eta" type="date" />
          <Field label="Valid through" name="expiry" type="date" />
          <button className="primary" disabled={action.busy}>
            Encrypt and submit test offer
          </button>
        </form>
      )}
      {address && (
        <button
          className="primary"
          disabled={action.busy}
          onClick={() => {
            setResult('')
            void action.run(async () => {
              const { provider, signer, who, contract, round } = await connect()
              if ((await contract.viewer()).toLowerCase() !== who.toLowerCase())
                throw Error('This wallet is not the designated viewer.')
              const version = walletVersion.current
              const [id, price] = await contract.output(round)
              const client = await clientFor(provider, signer),
                { FheTypes } = await import('@cofhe/sdk')
              await client.acp.createSelf({ issuer: who as `0x${string}` })
              const winner = await client
                  .decryptForView(id, FheTypes.Uint8)
                  .execute(),
                paise = await client
                  .decryptForView(price, FheTypes.Uint64)
                  .execute()
              if (version !== walletVersion.current) return
              setResult('Winning provider ' + winner + ' · ' + paise + ' paise')
            })
          }}
        >
          Decrypt winning result
        </button>
      )}
      {address && user.role === 'admin' && (
        <button
          className="outline"
          onClick={() => {
            if (confirm('Cancel this testnet round?'))
              void action.run(async () => {
                const { contract, round } = await connect()
                await remember(await contract.cancel(round))
                setStatus('Cancelled')
              })
          }}
        >
          Cancel test round
        </button>
      )}
      {action.feedback}
      {result && <p className="saved">{result}</p>}
      {receipt && <p>Wallet receipt · {receipt}</p>}
      <h3>Verified contract interaction history</h3>
      {history.data?.length ? (
        history.data.map((h) => (
          <a
            key={h.tx}
            href={'https://sepolia.etherscan.io/tx/' + h.tx}
            target="_blank"
            rel="noreferrer"
          >
            {h.tx}
          </a>
        ))
      ) : (
        <p>No verified interactions saved to this account.</p>
      )}
    </Card>
  )
}
